import os
import json, time, threading, uuid, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = os.environ.get("VERNAC_BASE", "/dev/shm/qwen4-35b-a3b")
ADAPTER = os.environ.get("VERNAC_ADAPTER", "/workspace/vc-sft/run/final_adapter")
VC_KEY = os.environ["VCF_API_KEY"]
if not VC_KEY:
    raise ValueError("VCF_API_KEY must not be empty")

print("loading tokenizer...", flush=True)
tok = AutoTokenizer.from_pretrained(BASE + "/tokenizer-compat")
print("loading model...", flush=True)
model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.bfloat16, attn_implementation="sdpa", device_map="cuda")
model = PeftModel.from_pretrained(model, ADAPTER)
model = model.merge_and_unload()
model.eval()
print("model ready", flush=True)
LOCK = threading.Lock()

def strip_think(s):
    s = re.sub(r"<think?>.*?</think?>\s*", "", s, flags=re.S)
    return s.strip()

def gen(body):
    messages = body.get("messages", [])
    kw = {"tokenize": False, "add_generation_prompt": True}
    ctk = body.get("chat_template_kwargs") or {"enable_thinking": False}
    if ctk: kw.update(ctk)
    text = tok.apply_chat_template(messages, **kw)
    ids = tok(text, return_tensors="pt", add_special_tokens=False).to("cuda")
    temperature = body.get("temperature")
    top_p = body.get("top_p")
    max_tokens = int(body.get("max_tokens") or 4096)
    do_sample = temperature is not None and temperature > 0
    gkw = dict(max_new_tokens=max_tokens, do_sample=do_sample, pad_token_id=tok.eos_token_id)
    if do_sample: gkw["temperature"] = temperature; gkw["top_p"] = top_p or 1.0
    with torch.no_grad():
        out = model.generate(**ids, **gkw)
    new = out[0][ids["input_ids"].shape[1]:]
    return strip_think(tok.decode(new, skip_special_tokens=True))

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def do_POST(self):
        auth = self.headers.get("Authorization", "")
        if auth != "Bearer " + VC_KEY:
            self.send_response(401); self.end_headers(); self.wfile.write(b'{"error":"unauthorized"}'); return
        if self.path != "/v1/chat/completions":
            self.send_response(404); self.end_headers(); return
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n))
        try:
            with LOCK:
                t0 = time.time()
                content = gen(body)
                dt = time.time() - t0
            resp = {"id": "chatcmpl-" + uuid.uuid4().hex[:12], "object": "chat.completion", "created": int(time.time()), "model": body.get("model", "vernac-ft"), "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}], "usage": {"total_tokens": 0}}
            data = json.dumps(resp).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data)
            print(f"[{dt:.1f}s] {len(content)} chars", flush=True)
        except Exception as e:
            import traceback; traceback.print_exc()
            data = json.dumps({"error": str(e)}).encode()
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data)

ThreadingHTTPServer(("0.0.0.0", 19123), H).serve_forever()