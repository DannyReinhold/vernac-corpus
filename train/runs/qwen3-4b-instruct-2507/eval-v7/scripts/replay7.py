import json, sys
sys.path.insert(0, "/workspace/vc-main9/eval")
import torch
from runner import ticket_prompt, load_json
from transformers import AutoModelForCausalLM, AutoTokenizer
ticket = load_json("/workspace/vc-main9/eval/tickets/ev-acc-007.json")
ctx = open("/workspace/vc-main9/eval/contexts/short.md").read().strip()
prompt = ticket_prompt(ticket, True)
m = AutoModelForCausalLM.from_pretrained("/workspace/qwen3-4b-ft-merged", dtype=torch.bfloat16, device_map="cuda")
t = AutoTokenizer.from_pretrained("/workspace/qwen3-4b-tok")
msgs = [{"role": "system", "content": ctx}, {"role": "user", "content": prompt}]
enc = t.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt").to("cuda")
import transformers
g = torch.Generator(device="cuda").manual_seed(1234)
out = m.generate(enc, max_new_tokens=2048, do_sample=True, temperature=0.2, top_p=0.9, pad_token_id=t.eos_token_id)
txt = t.decode(out[0][enc.shape[1]:], skip_special_tokens=True)
print("TFGEN_BEGIN")
print(txt[:1500])
print("TFGEN_END")
