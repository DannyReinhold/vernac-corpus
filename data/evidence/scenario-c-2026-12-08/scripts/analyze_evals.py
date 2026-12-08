#!/usr/bin/env python3
"""Per-ticket comparison of eval arms + first-daemon-diagnosis grouping."""
import json, re, sys, collections, os

OUT = "/w/vc-eval/out"

def load(p):
    recs = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    return recs

def split(recs):
    summary = None; tickets = {}
    for r in recs:
        if "summary" in r: summary = r["summary"]; continue
        tickets[r["id"]] = r
    return summary, tickets

def first_diag(t):
    tail = t.get("check_tail") or t.get("test_tail") or ""
    msgs = re.findall(r'\\"message\\":\\"(.*?)\\"', tail)
    if not msgs:
        msgs = re.findall(r'"message":"(.*?)"', tail)
    if not msgs:
        return None
    m = msgs[0].replace("\\n", " ")
    return m

def classify(msg):
    if msg is None: return "no-diagnostic"
    g = msg
    g = re.sub(r"'[A-Za-z_][A-Za-z0-9_]*'", "'X'", g)
    if "extraneous input" in g: kind = "extraneous-input"
    elif "mismatched input" in g: kind = "mismatched-input"
    elif "missing" in g and "expecting" in g: kind = "missing-token"
    elif "missing" in g: kind = "missing"
    elif "Unknown" in g: kind = "unknown-symbol"
    elif "no viable alternative" in g: kind = "no-viable-alt"
    else: kind = "other"
    wants = ""
    m2 = re.search(r"expecting \{(.*)\}", g)
    if m2:
        w = m2.group(1)
        for c in ("value", "aggregate", "entity", "usecase", "service", "suite", "scenario", "expect", "require", "validates", "namespace", "port", "adapter", "event", "listener", "permission", "role", "term"):
            if ("'" + c + "'") in w:
                wants += c + ","
    return kind + (("|wants:" + wants.strip(",")) if wants else "")

ARMS = {
  "ft-short":  OUT + "/live4-ft-short.jsonl",
  "base-full": OUT + "/live3-base-full.jsonl",
  "base-short":OUT + "/live3-base-short.jsonl",
  "ft-full":  OUT + "/live4-ft-full.jsonl",
}

data = {}
for name, p in ARMS.items():
    if not os.path.isfile(p):
        print(name, "MISSING"); continue
    s, t = split(load(p))
    data[name] = t
    print(name, "tickets:", len(t), "summary:", s)

def compile_rate(t):
    n_impl = [r for r in t.values() if r.get("kind") in ("implementation", "repair")]
    if not n_impl: return None
    ok = sum(1 for r in n_impl if r.get("check_exit") == 0)
    return "%d/%d" % (ok, len(n_impl))

print()
for name, t in data.items():
    p = sum(1 for r in t.values() if r.get("grade") == "pass")
    print("ARM", name, "pass", p, "/", len(t), "compile-rate(impl+repair):", compile_rate(t))

PAIRS = [("ft-full", "base-full"), ("ft-short", "base-short")]
for a, b in PAIRS:
    if a not in data or b not in data: continue
    print()
    print("PAIR", a, "vs", b)
    won, lost, same = [], [], []
    for tid in sorted(data[b]):
        ga = data[a].get(tid, {}).get("grade")
        gb = data[b][tid].get("grade")
        if ga is None: continue
        if ga == "pass" and gb != "pass": won.append(tid)
        elif ga != "pass" and gb == "pass": lost.append(tid)
        else: same.append(tid + ":" + ga)
    print(" won:", won)
    print(" lost:", lost)
    print(" same:", len(same))

print()
for name, t in data.items():
    cnt = collections.Counter()
    examples = {}
    for tid, r in sorted(t.items()):
        if r.get("grade") == "pass": continue
        c = classify(first_diag(r))
        cnt[c] += 1
        examples.setdefault(c, tid)
    print("DIAG-GROUPS", name)
    for c, n in cnt.most_common():
        print("  %3d  %-40s e.g. %s" % (n, c, examples[c]))
