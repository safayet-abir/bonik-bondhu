"""Own advisor LLM — QLoRA on Kaggle (OWN_AI_PLAN §4 B5). Kaggle script kernel, GPU T4 + internet on.
Input: private Kaggle dataset with chat_train.jsonl / chat_val.jsonl (to_chat.py). Output in /kaggle/working:
model-q4_k_m.gguf, train_log.json. The PC downloads it (kaggle kernels output) and pushes it to HF — no token here.
One run per base model; the same model serves design F (tool step + answer step) and design S (answer step only).
Choice of base model / design happens on the PC (B6, llama.cpp -t 2), not here."""
import json
import os
import random
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

BASE = os.environ.get("BB_BASE", "Qwen/Qwen3-1.7B")  # second run: Qwen/Qwen3-4B-Instruct-2507
MAX_TRAIN, MAX_VAL, MAX_LEN, EPOCHS, LR, SEED = 4000, 300, 2048, 2, 2e-4, 42
DATA = next(Path("/kaggle/input").rglob("chat_train.jsonl")).parent
WORK = Path("/kaggle/working")

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "peft", "bitsandbytes", "gguf", "sentencepiece"], check=True)
# Kaggle's torchao 0.10 breaks peft's LoRA loading (run 2, 9 Dec 2026); nothing here needs it
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
import torch  # noqa: E402
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training  # noqa: E402
from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, Trainer,  # noqa: E402
                          TrainingArguments)

random.seed(SEED)
tok = AutoTokenizer.from_pretrained(BASE)


def target(msg: dict) -> str:
    """The last assistant turn exactly as Qwen writes it (tool calls in <tool_call> JSON, as llama-server parses)."""
    if msg.get("tool_calls"):
        return "\n".join("<tool_call>\n" + json.dumps({"name": c["function"]["name"], "arguments": c["function"]["arguments"]},
                                                      ensure_ascii=False) + "\n</tool_call>" for c in msg["tool_calls"])
    return msg["content"]


def encode(ex: dict) -> dict | None:
    prompt = tok.apply_chat_template(ex["messages"][:-1], tools=ex["tools"], tokenize=False,
                                     add_generation_prompt=True, enable_thinking=False)
    p = tok(prompt, add_special_tokens=False)["input_ids"]
    t = tok(target(ex["messages"][-1]) + "<|im_end|>\n", add_special_tokens=False)["input_ids"]
    if len(p) + len(t) > MAX_LEN:
        return None
    return {"input_ids": p + t, "labels": [-100] * len(p) + t}  # loss only on the answer / tool call


def load(name: str, cap: int) -> list[dict]:
    rows = [json.loads(l) for l in (DATA / name).open(encoding="utf-8")]
    by = defaultdict(list)  # balanced by intent + step, seeded
    for r in rows:
        by[(r["intent"], r["step"])].append(r)
    for v in by.values():
        random.shuffle(v)
    out, k = [], 0
    while len(out) < min(cap, len(rows)):
        for v in by.values():
            if k < len(v) and len(out) < cap:
                out.append(v[k])
        k += 1
    enc = [e for e in map(encode, out) if e]
    print(name, "rows", len(rows), "sampled", len(out), "kept (<= max len)", len(enc), flush=True)
    return enc


train, val = load("chat_train.jsonl", MAX_TRAIN), load("chat_val.jsonl", MAX_VAL)


def collate(batch):
    n = max(len(b["input_ids"]) for b in batch)
    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    return {"input_ids": torch.tensor([b["input_ids"] + [pad] * (n - len(b["input_ids"])) for b in batch]),
            "labels": torch.tensor([b["labels"] + [-100] * (n - len(b["labels"])) for b in batch]),
            "attention_mask": torch.tensor([[1] * len(b["input_ids"]) + [0] * (n - len(b["input_ids"])) for b in batch])}


model = AutoModelForCausalLM.from_pretrained(BASE, device_map="auto", dtype=torch.float16, quantization_config=
                                             BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                                bnb_4bit_compute_dtype=torch.float16))
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                                         target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj",
                                                         "up_proj", "down_proj"]))
args = TrainingArguments(output_dir=str(WORK / "ckpt"), num_train_epochs=EPOCHS, learning_rate=LR,
                         per_device_train_batch_size=1, gradient_accumulation_steps=16, per_device_eval_batch_size=1,
                         warmup_steps=max(1, len(train) * EPOCHS // 16 // 20), lr_scheduler_type="cosine", fp16=True, logging_steps=10,
                         eval_strategy="epoch", save_strategy="epoch", save_total_limit=2, load_best_model_at_end=True,
                         metric_for_best_model="eval_loss", report_to=[], seed=SEED, remove_unused_columns=False,
                         train_sampling_strategy="group_by_length")
trainer = Trainer(model=model, args=args, train_dataset=train, eval_dataset=val, data_collator=collate)
trainer.train()
(WORK / "train_log.json").write_text(json.dumps({"base": BASE, "n_train": len(train), "n_val": len(val),
                                                 "log": trainer.state.log_history}, indent=1))

# merge LoRA into a fp16 copy of the base, then GGUF Q4_K_M with llama.cpp
merged = WORK / "merged"
best = trainer.state.best_model_checkpoint
del model, trainer
torch.cuda.empty_cache()
from peft import PeftModel  # noqa: E402

base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16, device_map="cpu")
PeftModel.from_pretrained(base, best).merge_and_unload().save_pretrained(merged, safe_serialization=True)
tok.save_pretrained(merged)
sh = lambda c: subprocess.run(c, shell=True, check=True)  # noqa: E731
sh("git clone -q --depth 1 https://github.com/ggml-org/llama.cpp /kaggle/temp/llama.cpp")
sh(f"{sys.executable} -m pip install -q -r /kaggle/temp/llama.cpp/requirements/requirements-convert_hf_to_gguf.txt")
sh(f"{sys.executable} /kaggle/temp/llama.cpp/convert_hf_to_gguf.py {merged} --outtype f16 --outfile /kaggle/temp/f16.gguf")
sh("cmake -S /kaggle/temp/llama.cpp -B /kaggle/temp/build -DGGML_CUDA=OFF -DLLAMA_CURL=OFF > /dev/null"
   " && cmake --build /kaggle/temp/build --target llama-quantize -j 4 > /dev/null")
sh(f"/kaggle/temp/build/bin/llama-quantize /kaggle/temp/f16.gguf {WORK / 'model-q4_k_m.gguf'} Q4_K_M")
sh(f"rm -rf {merged} {WORK / 'ckpt'} /kaggle/temp/f16.gguf")  # only the GGUF + log leave Kaggle
print("done", BASE, (WORK / "model-q4_k_m.gguf").stat().st_size // 2**20, "MB")
