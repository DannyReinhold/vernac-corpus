import json, glob, os, random
from transformers import AutoTokenizer
BASE = "/workspace/vc-sft"
MD = BASE + "/models/qwen4-35b-a3b"
tcd = MD + "/tokenizer-compat"
tok = AutoTokenizer.from_pretrained(tcd if os.path.isdir(tcd) else MD)
def norm(msgs):
    out = []
    for m in msgs:
        m = dict(m)
        tcs = m.get("tool_calls")
        if tcs:
            nt = []
            for tc in tcs:
                tc = dict(tc)
                f = dict(tc.get("function") or {})
                a = f.get("arguments")
                if isinstance(a, str):
                    try: f["arguments"] = json.loads(a)
                    except Exception: f["arguments"] = {}
                tc["function"] = f
                nt.append(tc)
            m["tool_calls"] = nt
        out.append(m)
    return out
def render(msgs, tools):
    kw = {"tokenize": False, "add_generation_prompt": False, "enable_thinking": False}
    if tools: kw["tools"] = tools
    return tok.apply_chat_template(norm(msgs), **kw)
def enc(t):
    return tok.encode(t, add_special_tokens=False)
groups = {}
stats = {}
alll = []
for f in sorted(glob.glob(BASE + "/sft-chat/*.jsonl")):
    g = os.path.basename(f)[:-6]
    groups[g] = []
    for line in open(f):
        s = json.loads(line)
        msgs, tools = s["messages"], s.get("tools")
        mask = s.get("loss_mask")
        ids = enc(render(msgs, tools))
        # prefix boundaries
        lens = []
        for i in range(len(msgs)):
            lens.append(len(enc(render(norm(msgs[:i+1]), tools))))
        if lens[-1] != len(ids):
            print("PREFIX-MISMATCH", s.get("id"), lens[-1], len(ids))
        labels = [-100]*len(ids)
        prev = 0
        for i, L in enumerate(lens):
            m = (mask[i] if mask else (msgs[i]["role"]=="assistant"))
            if m:
                for j in range(prev, L): labels[j] = ids[j]
            prev = L
        groups[g].append({"id": s.get("id"), "group": g,
            "input_ids": ids, "labels": labels})
        alll.append(len(ids))
    L = sorted(len(x["input_ids"]) for x in groups[g])
    stats[g] = {"n": len(L), "total": sum(L), "min": L[0],
        "p50": L[len(L)//2], "p90": L[int(len(L)*0.9)],
        "p95": L[int(len(L)*0.95)], "max": L[-1]}
alll.sort()
N = len(alll)
stats["ALL"] = {"n": N, "total": sum(alll), "min": alll[0],
    "p50": alll[N//2], "p90": alll[int(N*0.9)], "p95": alll[int(N*0.95)],
    "max": alll[-1], "over_16384": sum(1 for x in alll if x>16384),
    "over_32768": sum(1 for x in alll if x>32768)}
# stratified dev split
DEVQ = {"exercise-classic": 4, "one-shot-eval-protocol": 3,
        "one-shot-verdict-protocol": 1, "worker-multiturn": 4}
rng = random.Random(20261208)
train, dev = [], []
for g, items in groups.items():
    items.sort(key=lambda x: x["id"] or "")
    k = DEVQ.get(g, 1)
    idx = set(rng.sample(range(len(items)), k))
    for i, it in enumerate(items):
        (dev if i in idx else train).append(it)
os.makedirs(BASE + "/dataset", exist_ok=True)
for name, data in (("train", train), ("dev", dev)):
    with open(BASE + "/dataset/%s.jsonl" % name, "w") as w:
        for r in data: w.write(json.dumps(r) + chr(10))
stats["dev_ids"] = sorted(x["id"] for x in dev)
json.dump(stats, open(BASE + "/seq-stats.json", "w"), indent=1)
print(json.dumps(stats, indent=1))
print("train", len(train), "dev", len(dev))