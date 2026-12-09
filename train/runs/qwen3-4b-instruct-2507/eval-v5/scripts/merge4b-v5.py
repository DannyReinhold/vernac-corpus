import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
base = "/root/qwen3-4b"
adapter = "/workspace/vc-sft/run-4b-v5/final_adapter"
out = "/root/qwen3-4b-ft-merged"
m = AutoModelForCausalLM.from_pretrained(base, dtype=torch.bfloat16, device_map="cuda")
m = PeftModel.from_pretrained(m, adapter)
m = m.merge_and_unload()
m = m.to("cpu")
m.save_pretrained(out)
t = AutoTokenizer.from_pretrained(adapter)
t.save_pretrained(out)
print("MERGED", out)
