"""Own advisor LLM v2 — QLoRA on Kaggle (OWN_AI_PLAN §10). Input: private datasets with chat2_{train,val}.jsonl and,
for the 4B model, the v1 LoRA adapter (training goes on from it). The same kernel merges and writes model-q4_k_m.gguf;
the adapter is saved first, so a failed merge loses nothing. Big files stay in /kaggle/temp (run 3, v1: /kaggle/working
was too small). BASE is replaced by the push script. Stops itself before Kaggle's 12-hour limit."""
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

BASE = "@BASE@"
MAX_LEN, EPOCHS, SEED, TRAIN_HOURS = 1536, 1, 42, 8.0
INPUT, WORK, TEMP = Path("/kaggle/input"), Path("/kaggle/working"), Path("/kaggle/temp")
TEMP.mkdir(exist_ok=True)
DATA = next(INPUT.rglob("chat2_train.jsonl")).parent
OLD = next((p.parent for p in INPUT.rglob("adapter_config.json")
            if json.loads(p.read_text())["base_model_name_or_path"] == BASE), None)
LR = 1e-4 if OLD else 2e-4
sh = lambda c: subprocess.run(c, shell=True, check=True)  # noqa: E731
sh(f"{sys.executable} -m pip install -q peft bitsandbytes gguf sentencepiece")
sh(f"{sys.executable} -m pip uninstall -y -q torchao || true")  # breaks peft's LoRA loading on Kaggle
os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # with two GPUs the Trainer doubles the batch on one of them: out of memory (14 Dec)
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
import torch  # noqa: E402
from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training  # noqa: E402
from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, Trainer, TrainerCallback,  # noqa: E402
                          TrainingArguments)

random.seed(SEED)
tok = AutoTokenizer.from_pretrained(BASE)


def target(msg):
    if msg.get("tool_calls"):
        return "\n".join("<tool_call>\n" + json.dumps({"name": c["function"]["name"], "arguments": c["function"]["arguments"]},
                                                      ensure_ascii=False) + "\n</tool_call>" for c in msg["tool_calls"])
    return msg["content"]


def encode(ex):
    prompt = tok.apply_chat_template(ex["messages"][:-1], tools=ex["tools"], tokenize=False, add_generation_prompt=True,
                                     enable_thinking=False)
    p = tok(prompt, add_special_tokens=False)["input_ids"]
    t = tok(target(ex["messages"][-1]) + "<|im_end|>\n", add_special_tokens=False)["input_ids"]
    return {"input_ids": p + t, "labels": [-100] * len(p) + t} if len(p) + len(t) <= MAX_LEN else None


def load(name, cap=None):
    rows = [json.loads(line) for line in (DATA / name).open(encoding="utf-8")][:cap]
    enc = [e for e in map(encode, rows) if e]
    print(name, len(rows), "kept", len(enc), "mean tokens", sum(len(e["input_ids"]) for e in enc) // len(enc), flush=True)
    return enc


def collate(batch):
    """One example, no padding. Only the answer's positions get logits (151,000 words each): same loss, far less memory."""
    (b,) = batch
    start = next(i for i, x in enumerate(b["labels"]) if x != -100) - 1  # this position predicts the answer's first token
    return {"input_ids": torch.tensor([b["input_ids"]]), "attention_mask": torch.ones(1, len(b["input_ids"]), dtype=torch.long),
            "labels": torch.tensor([b["labels"][start:]]), "logits_to_keep": len(b["labels"]) - start}


class StopInTime(TrainerCallback):
    def on_step_end(self, args, state, control, **kw):
        if time.time() - START > TRAIN_HOURS * 3600:
            control.should_training_stop = True


train, val = load("chat2_train.jsonl"), load("chat2_val.jsonl", 240)
print("base", BASE, "| continue from", OLD, "| gpus", torch.cuda.device_count(), torch.cuda.get_device_name(0), flush=True)
model = AutoModelForCausalLM.from_pretrained(BASE, device_map={"": 0}, dtype=torch.float16, quantization_config=
                                             BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                                bnb_4bit_compute_dtype=torch.float16))
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
if OLD:
    model = PeftModel.from_pretrained(model, str(OLD), is_trainable=True)
else:
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM", target_modules=[
        "q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
model.print_trainable_parameters()
steps = len(train) * EPOCHS // 16
trainer = Trainer(model=model, train_dataset=train, eval_dataset=val, data_collator=collate, callbacks=[StopInTime()],
                  args=TrainingArguments(
                      output_dir=str(TEMP / "ckpt"), num_train_epochs=EPOCHS, learning_rate=LR, per_device_train_batch_size=1,
                      gradient_accumulation_steps=16, per_device_eval_batch_size=1, warmup_steps=max(1, steps // 20),
                      lr_scheduler_type="cosine", fp16=True, logging_steps=10, eval_strategy="steps", eval_steps=max(20, steps // 4),
                      save_strategy="no", report_to=[], seed=SEED, remove_unused_columns=False,
                      train_sampling_strategy="group_by_length"))
START = time.time()
trainer.train()
model.save_pretrained(WORK / "adapter")
(WORK / "train_log.json").write_text(json.dumps({"base": BASE, "continued": bool(OLD), "n_train": len(train), "n_val": len(val),
                                                 "log": trainer.state.log_history}, indent=1))
print("adapter saved", round((time.time() - START) / 60), "min", flush=True)

del model, trainer
torch.cuda.empty_cache()
merged = TEMP / "merged"
base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16, device_map="cpu", low_cpu_mem_usage=True)
PeftModel.from_pretrained(base, str(WORK / "adapter")).merge_and_unload().save_pretrained(merged, safe_serialization=True)
tok.save_pretrained(merged)
del base
sh(f"git clone -q --depth 1 https://github.com/ggml-org/llama.cpp {TEMP}/llama.cpp")
sh(f"{sys.executable} {TEMP}/llama.cpp/convert_hf_to_gguf.py {merged} --outtype f16 --outfile {TEMP}/f16.gguf")
sh(f"cmake -S {TEMP}/llama.cpp -B {TEMP}/build -DGGML_CUDA=OFF -DLLAMA_CURL=OFF > /dev/null"
   f" && cmake --build {TEMP}/build --target llama-quantize -j {os.cpu_count() or 4} > /dev/null")
sh(f"{TEMP}/build/bin/llama-quantize {TEMP}/f16.gguf {WORK}/model-q4_k_m.gguf Q4_K_M")
print("done", BASE, (WORK / "model-q4_k_m.gguf").stat().st_size // 2**20, "MB", flush=True)
