import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
base = AutoModelForCausalLM.from_pretrained('/workspace/qwen3-4b-base', dtype=torch.bfloat16, attn_implementation='sdpa')
model = PeftModel.from_pretrained(base, '/workspace/run-4b-v8/final_adapter')
model = model.merge_and_unload()
model.save_pretrained('/workspace/qwen3-4b-ft-merged')
tok = AutoTokenizer.from_pretrained('/workspace/qwen3-4b-tok')
tok.save_pretrained('/workspace/qwen3-4b-ft-merged')
print('MERGE_DONE', flush=True)
