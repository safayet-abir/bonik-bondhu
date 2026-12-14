"""LoRA adapter (from kaggle_train.py's checkpoint) + base model -> merged fp16 -> GGUF Q4_K_M, on the PC's CPU.
Used when the Kaggle run trained fine but its own merge step failed (run 2, 9 Dec 2026: torchao clash).
Usage (ML venv):  python -I merge_gguf.py <adapter dir> <base model> <out.gguf> <llama.cpp src> <llama-quantize.exe>"""
import shutil
import subprocess
import sys
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

adapter, base_name, out, src, quant = sys.argv[1:6]
work = Path(out).parent / "merge_work"
merged, f16 = work / "merged", work / "f16.gguf"
work.mkdir(parents=True, exist_ok=True)
base = AutoModelForCausalLM.from_pretrained(base_name, dtype=torch.float16, device_map="cpu", low_cpu_mem_usage=True)
PeftModel.from_pretrained(base, adapter).merge_and_unload().save_pretrained(merged, safe_serialization=True)
AutoTokenizer.from_pretrained(base_name).save_pretrained(merged)
del base
subprocess.run([sys.executable, str(Path(src) / "convert_hf_to_gguf.py"), str(merged), "--outtype", "f16",
                "--outfile", str(f16)], check=True)
subprocess.run([quant, str(f16), out, "Q4_K_M"], check=True)
shutil.rmtree(work)  # only the Q4_K_M file stays
print("done", out, Path(out).stat().st_size // 2**20, "MB")
