"""Merge-only Kaggle kernel (CPU): LoRA adapter (a Kaggle dataset) + base -> merged fp16 -> GGUF Q4_K_M.
Used when kaggle_train.py trained fine but its own merge step failed (run 3, 4B, 9-10 Dec 2026: the 8 GB merged
model did not fit in /kaggle/working next to the checkpoints -> model.safetensors 0 bytes). Big files go to
/kaggle/temp; only the GGUF lands in /kaggle/working. Base model: read from the adapter's adapter_config.json."""
import json
import os
import subprocess
import sys
from pathlib import Path

ADAPTER = next(Path("/kaggle/input").rglob("adapter_config.json")).parent
BASE = json.loads((ADAPTER / "adapter_config.json").read_text())["base_model_name_or_path"]
TEMP, WORK = Path("/kaggle/temp"), Path("/kaggle/working")
TEMP.mkdir(exist_ok=True)
sh = lambda c: subprocess.run(c, shell=True, check=True)  # noqa: E731

sh(f"{sys.executable} -m pip install -q peft gguf sentencepiece")
sh(f"{sys.executable} -m pip uninstall -y -q torchao || true")  # breaks peft LoRA loading on Kaggle (run 2)
import torch  # noqa: E402
from peft import PeftModel  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

print("base", BASE, "adapter", ADAPTER, flush=True)
merged = TEMP / "merged"
base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16, device_map="cpu", low_cpu_mem_usage=True)
PeftModel.from_pretrained(base, str(ADAPTER)).merge_and_unload().save_pretrained(merged, safe_serialization=True)
AutoTokenizer.from_pretrained(BASE).save_pretrained(merged)
del base
sh(f"git clone -q --depth 1 https://github.com/ggml-org/llama.cpp {TEMP / 'llama.cpp'}")
# not llama.cpp's convert requirements: they pin transformers 4.x, which cannot read the tokenizer files transformers 5
# just saved ('list' object has no attribute 'keys', merge run 1, 13 Dec 2026); gguf + sentencepiece are enough
sh(f"{sys.executable} {TEMP / 'llama.cpp/convert_hf_to_gguf.py'} {merged} --outtype f16 --outfile {TEMP / 'f16.gguf'}")
sh(f"cmake -S {TEMP / 'llama.cpp'} -B {TEMP / 'build'} -DGGML_CUDA=OFF -DLLAMA_CURL=OFF > /dev/null"
   f" && cmake --build {TEMP / 'build'} --target llama-quantize -j {os.cpu_count() or 4} > /dev/null")
out = WORK / "model-q4_k_m.gguf"
sh(f"{TEMP / 'build/bin/llama-quantize'} {TEMP / 'f16.gguf'} {out} Q4_K_M")
print("done", BASE, out.stat().st_size // 2**20, "MB", flush=True)
