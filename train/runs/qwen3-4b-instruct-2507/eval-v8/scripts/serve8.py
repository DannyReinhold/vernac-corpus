import os, json, time, threading, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
MERGED = os.environ.get('VERNAC_MERGED', '/workspace/qwen3-4b-ft-merged')
VC_KEY = os.environ['VCF_API_KEY']
MODEL_NAME = 'vc-ft-4b'
tok = AutoTokenizer.from_pretrained(MERGED)
model = AutoModelForCausalLM.from_pretrained(MERGED, dtype=torch.bfloat16, attn_implementation='sdpa')
model.to('cuda'); model.eval()
LOCK = threading.Lock()
def strip_think(s):
    s = re.sub(r'<think?>.*?</think?>\s*', '', s, flags=re.S)
    return s.strip()
def gen(body):
    messages = body.get('messages', [])
    kw = {'tokenize': False, 'add_generation_prompt': True}
    ctk = body.get('chat_template_kwargs') or {'enable_thinking': False}
    if ctk: kw.update(ctk)
    text = tok.apply_chat_template(messages, **kw)
    ids = tok(text, return_tensors='pt', add_special_tokens=False).to('cuda')
    temperature = body.get('temperature'); top_p = body.get('top_p')
    max_tokens = int(body.get('max_tokens') or 16384)
    do_sample = temperature is not None and temperature > 0
    gkw = dict(max_new_tokens=max_tokens, do_sample=do_sample, pad_token_id=tok.eos_token_id)
    if do_sample:
        gkw['temperature'] = temperature; gkw['top_p'] = top_p or 1.0
    with LOCK, torch.no_grad():
        out = model.generate(**ids, **gkw)
    new = out[0][ids['input_ids'].shape[1]:]
    return strip_think(tok.decode(new, skip_special_tokens=True))
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
    def do_POST(self):
        if self.headers.get('Authorization', '') != 'Bearer ' + VC_KEY:
            self.send_response(401); self.end_headers(); self.wfile.write(b'{"error":"unauthorized"}')
            return
        n = int(self.headers.get('Content-Length', 0))
        try:
            body = json.loads(self.rfile.read(n)) if n else {}
            text = gen(body)
            resp = {'id': 'cmpl-' + str(int(time.time()*1000)), 'object': 'chat.completion', 'created': int(time.time()), 'model': MODEL_NAME, 'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': text}, 'finish_reason': 'stop'}], 'usage': {'completion_tokens': len(text), 'total_tokens': len(text)}}
            data = json.dumps(resp).encode()
            self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
        except Exception as e:
            data = json.dumps({'error': str(e)}).encode()
            self.send_response(500); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
ThreadingHTTPServer(('0.0.0.0', int(os.environ.get('VC_PORT', '19123'))), H).serve_forever()
