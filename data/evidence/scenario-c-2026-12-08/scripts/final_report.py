#!/usr/bin/env python3
"""Final report: eval arms comparison + error-class excerpts from raw captures."""
import json, re, os, collections

OUT = "/w/vc-eval/out"

def load(p):
    if not os.path.isfile(p): return None
    return [json.loads(l) for l in open(p) if l.strip()]

def tickets(recs):
    t = {}
    for r in recs or []:
        if "summary" not in r: t[r["id"]] = r
    return t

ARMS = {
  "ft-short": "live4-ft-short.jsonl",
  "ft-full": "live4-ft-full.jsonl",
  "base-full": "live3-base-full.jsonl",
  "base-short": "live3-base-short.jsonl",
  "ft-short-raw": "live6-ft-short-raw.jsonl",
  "ft-full-raw": "live6-ft-full-raw.jsonl",
  "base-short-raw": "live5-base-short-raw.jsonl",
  "base-full-raw": "live5-base-full-raw.jsonl",
}
data = {k: tickets(load(os.path.join(OUT, v))) for k, v in ARMS.items()}
for k, v in data.items():
    print("ARM", k, "tickets:", len(v), "pass:", sum(1 for r in v.values() if r.get("grade") == "pass"))

def crate(t):
    im = [r for r in t.values() if r.get("kind") in ("implementation", "repair")]
    return (sum(1 for r in im if r.get("check_exit") == 0), len(im))

print()
for k, t in data.items():
    if not t: continue
    c, n = crate(t)
    print("COMPILE", k, "%d/%d" % (c, n))

print()
for a, b in (("ft-full", "base-full"), ("ft-short", "base-short")):
    if not data.get(a) or not data.get(b): continue
    won = [tid for tid in data[b] if data[a].get(tid, {}).get("grade") == "pass" and data[b][tid].get("grade") != "pass"]
    lost = [tid for tid in data[b] if data[a].get(tid, {}).get("grade") != "pass" and data[b][tid].get("grade") == "pass"]
    print("PAIR", a, "vs", b, "| won:", len(won), won, "| lost:", len(lost), lost)

# error classes from raw answers: find the failing constructs in raw model output
print()
def raw_answer(config, tid):
    p = os.path.join(OUT, "raw", config, tid + ".json")
    if not os.path.isfile(p): return None
    d = json.load(open(p))
    return d.get("raw_answer")

def find_bad_constructs(text):
    """Return list of (error_class, excerpt) found in a model answer."""
    hits = []
    for m in re.finditer(r"value\s+[A-Z]\w*\s*(?:\([^)]*\))?\s*\{", text):
        hits.append(("value-brace-body", m.group(0)))
    for m in re.finditer(r"\bwraps\b", text):
        s = max(0, m.start() - 40)
        hits.append(("wraps-keyword", text[s:m.end() + 40]))
    for m in re.finditer(r"\benum\s+[A-Z]\w*", text):
        s = max(0, m.start() - 20)
        hits.append(("enum-keyword", text[s:m.end() + 40]))
    for m in re.finditer(r"self\s+int\b", text):
        s = max(0, m.start() - 40)
        hits.append(("self-int-access", text[s:m.end() + 40]))
    return hits

for arm in ("ft-short-raw", "ft-full-raw", "base-short-raw", "base-full-raw"):
    t = data.get(arm)
    if not t: continue
    cfgname = arm.replace("-raw", "") + "-raw"
    cnt = collections.Counter(); ex = {}
    for tid, r in sorted(t.items()):
        if r.get("grade") == "pass": continue
        ra = raw_answer(cfgname, tid)
        if not ra: continue
        for cls, snippet in find_bad_constructs(ra):
            cnt[cls] += 1
            ex.setdefault(cls, (tid, snippet))
    print("RAW-ERROR-CLASSES", arm)
    for cls, n in cnt.most_common():
        tid, snip = ex[cls]
        print("  %3d  %-20s  e.g. %s: %r" % (n, cls, tid, snip[:160]))
print("REPORT_DONE")