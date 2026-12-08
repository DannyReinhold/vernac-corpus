import json, glob, os
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained("/workspace/vc-sft/models/qwen4-35b-a3b", trust_remote_code=True)
out = {}
alll = []
for f in sorted(glob.glob("/workspace/vc-sft/sft-chat/*.jsonl")):
    g = os.path.basename(f)[:-6]
    ls = []
    for line in open(f):
        s = json.loads(line)
        kw = {"tokenize": False, "add_generation_prompt": False}
        if s.get("tools"): kw["tools"] = s["tools"]
        text = tok.apply_chat_template(s["messages"], **kw)
        n = len(tok.encode(text, add_special_tokens=False))
        ls.append(n)
    ls.sort()
    out[g] = {"samples": len(ls), "total": int(sum(ls)), "min": int(ls[0]),
      "p50": int(ls[len(ls)//2]), "p90": int(ls[int(len(ls)*0.9)]),
      "p95": int(ls[int(len(ls)*0.95)]), "max": int(ls[-1])}
    alll.extend(ls)
alll.sort()
out["ALL"] = {"samples": len(alll), "total": int(sum(alll)), "min": int(alll[0]),
  "p50": int(alll[len(alll)//2]), "p90": int(alll[int(len(alll)*0.9)]),
  "p95": int(alll[int(len(alll)*0.95)]), "max": int(alll[-1]),
  "over_16384": int(sum(1 for x in alll if x > 16384)),
  "over_32768": int(sum(1 for x in alll if x > 32768))}
out["tokenizer"] = str(type(tok).__name__)
json.dump(out, open("/workspace/vc-sft/seq-stats.json", "w"), indent=1)
print(json.dumps(out, indent=1))