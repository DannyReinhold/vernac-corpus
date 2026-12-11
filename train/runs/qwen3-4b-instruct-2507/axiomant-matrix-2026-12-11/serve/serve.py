import os, json, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = '/root/base-qwen3-4b'
ADAPTER = '/adapters/adapters/qwen3-4b-v8/final_adapter'
KEY = os.environ.get('SERVE_API_KEY', '')
PORT = int(os.environ.get('PORT', '19123'))
MAXLEN = int(os.environ.get('MAXLEN', '8192'))
MODEL_ID = 'vc-ft-4b-v8'

print('loading tokenizer...', flush=True)
tok = AutoTokenizer.from_pretrained(ADAPTER)
print('loading base model...', flush=True)
model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.bfloat16, device_map='cuda', attn_implementation='sdpa')
print('applying adapter...', flush=True)
model = PeftModel.from_pretrained(model, ADAPTER)
model = model.merge_and_unload()
model.eval()
gen_lock = threading.Lock()
REQLOG = '/root/reqlog'
os.makedirs(REQLOG, exist_ok=True)
req_counter = [0]
print('ready', flush=True)

TOOL_CALL_RE = re.compile(r'<tool_call\s*>\s*(\{.*?\})\s*</tool_call\s*>', re.S)

def parse_tool_calls(text):
    calls = []
    def rep(m):
        try:
            obj = json.loads(m.group(1))
            name = obj.get('name') or obj.get('function', {}).get('name')
            args = obj.get('arguments')
            if args is None: args = obj.get('parameters', {})
            if name:
                calls.append({'id': 'call-' + str(len(calls)), 'type': 'function',
                              'function': {'name': name,
                                           'arguments': args if isinstance(args, str) else json.dumps(args, ensure_ascii=False)}})
                return ''
        except Exception:
            pass
        return m.group(0)
    stripped = TOOL_CALL_RE.sub(rep, text)
    return calls, stripped

class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, fmt, *a):
        print('req:', fmt % a, flush=True)
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def _auth(self):
        if not KEY: return True
        return self.headers.get('Authorization', '') == 'Bearer ' + KEY

    def do_GET(self):
        if self.path.startswith('/v1/models'):
            if not self._auth(): self._send(401, {'error': {'message': 'unauthorized'}}); return
            self._send(200, {'object': 'list', 'data': [{'id': MODEL_ID, 'object': 'model'}]})
        elif self.path == '/health':
            self._send(200, {'status': 'ok'})
        else:
            self._send(404, {'error': {'message': 'not found'}})
    def do_POST(self):
        n = int(self.headers.get('Content-Length', '0'))
        body = self.rfile.read(n)
        if self.path != '/v1/chat/completions':
            self._send(404, {'error': {'message': 'not found'}}); return
        if not self._auth():
            self._send(401, {'error': {'message': 'unauthorized'}}); return
        try: req = json.loads(body)
        except Exception: self._send(400, {'error': {'message': 'bad json'}}); return
        req_counter[0] += 1
        try:
            with open(os.path.join(REQLOG, 'req-%04d.json' % req_counter[0]), 'w') as f:
                json.dump(req, f, ensure_ascii=False, indent=1)
        except Exception:
            pass
        messages = req.get('messages', [])
        tools = req.get('tools') or None
        try:
            prompt = tok.apply_chat_template(messages, tools=tools, tokenize=False, add_generation_prompt=True)
        except Exception as e:
            self._send(500, {'error': {'message': 'template: ' + str(e)}}); return
        inputs = tok(prompt, return_tensors='pt').to('cuda')
        n_in = inputs.input_ids.shape[1]
        max_tokens = int(req.get('max_tokens') or 8192)
        do_sample = float(req.get('temperature') or 0.0) > 0
        kwargs = {}
        if do_sample:
            kwargs = {'temperature': float(req.get('temperature') or 1.0), 'top_p': float(req.get('top_p') or 1.0)}
        with gen_lock, torch.no_grad():
            t0 = time.time()
            out = model.generate(**inputs, max_new_tokens=min(max_tokens, MAXLEN), do_sample=do_sample, pad_token_id=tok.eos_token_id, **kwargs)
        raw = tok.decode(out[0][n_in:], skip_special_tokens=False)
        raw = re.sub(r'<think\s*>.*?</think\s*>', '', raw, flags=re.S)
        calls, text = parse_tool_calls(raw)
        text = text.strip()
        if not calls:
            text = tok.decode(out[0][n_in:], skip_special_tokens=True).strip()
        n_out = out.shape[1] - n_in
        dt = time.time() - t0
        print('gen: in=%d out=%d %.1fs (%.1f tok/s) tools=%d' % (n_in, n_out, dt, n_out/max(dt,0.01), len(calls)), flush=True)

        msg = {'role': 'assistant', 'content': text if text else None}
        finish = 'stop'
        if calls:
            msg['tool_calls'] = calls
            finish = 'tool_calls'
        self._send(200, {'id': 'chatcmpl-' + str(int(time.time() * 1000)), 'object': 'chat.completion', 'model': req.get('model', MODEL_ID), 'choices': [{'index': 0, 'finish_reason': finish, 'message': msg}], 'usage': {'prompt_tokens': n_in, 'completion_tokens': n_out, 'total_tokens': n_in + n_out}})

ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()

