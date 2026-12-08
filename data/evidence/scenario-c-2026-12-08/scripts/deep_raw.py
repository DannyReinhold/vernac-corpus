#!/usr/bin/env python3
"""Deep analysis of raw eval answers (raw capture runs, 2026-12-08)."""
import json, re, os, collections

OUT = "/w/vc-eval/out"
ARMS = ["qwen4-ft-short-raw", "qwen4-ft-full-raw", "qwen4-base-short-raw", "qwen4-base-full-raw"]

def load_tickets(p):
    if not os.path.isfile(p): return {}
    t = {}
    for l in open(p):
        if not l.strip(): continue
        r = json.loads(l)
        if "summary" not in r: t[r["id"]] = r
    return t

def raw_dir(arm):
    return os.path.join(OUT, "raw", arm)

# ---------- protocol compliance ----------
def protocol_compliance(ra):
    if not ra: return "missing"
    s = ra.strip()
    if s.startswith("```"): return "code-fence"
    try:
        d = json.loads(s)
        if isinstance(d, dict) and ("files" in d or "verdict" in d):
            return "ok"
        return "json-but-wrong-keys"
    except Exception:
        return "not-json"

# ---------- construct analysis of the model file ----------
def extract_file(ra, suffix):
    if not ra: return None
    try:
        d = json.loads(ra.strip())
    except Exception:
        return None
    for p, c in (d.get("files") or {}).items():
        if p.endswith(suffix):
            return c
    return None

def construct_stats(model, rules):
    s = {"ns_main": None, "ns_rules": None, "value_ok": 0, "value_brace": 0,
         "wraps": 0, "enum_kw": 0, "enum_ok": 0, "self_int": 0, "self_intvalue": 0}
    if model is None: return s
    s["ns_main"] = bool(re.search(r"namespace [a-z][\w.]*;", model))
    s["ns_rules"] = bool(rules and re.search(r"namespace [a-z][\w.]*;", rules))
    s["value_ok"] = len(re.findall(r"value [A-Z]\w*\([^)]*\)\s*validates", model))
    s["value_brace"] = len(re.findall(r"value [A-Z]\w*(?:\([^)]*\))?(?<!validates\s)\s*\{", model)) - s["value_brace"]
    s["value_brace"] = len([m for m in re.finditer(r"value [A-Z]\w*(\([^)]*\))?\s*\{", model)
                            if "validates" not in model[m.start():m.end()+12]])
    s["wraps"] = len(re.findall(r"\bwraps\b", model))
    s["enum_kw"] = len(re.findall(r"\benum\s+[A-Z]\w*", model))
    s["enum_ok"] = len(re.findall(r"value [A-Z]\w*\s*=\s*[A-Z]\w*\s*\|", model))
    s["self_int"] = len(re.findall(r"self\s+int\b", model))
    s["self_intvalue"] = len(re.findall(r"self\s+intValue", model))
    return s

# ---------- first error line correlation ----------
def first_error_line(check_out, model):
    if not check_out or model is None: return None
    m = re.search(r'"line":(\d+)', check_out)
    if not m: return None
    lines = model.split("\n")
    i = int(m.group(1)) - 1
    if 0 <= i < len(lines):
        return (int(m.group(1)), lines[i].strip()[:120])
    return None

print("=" * 100)
for arm in ARMS:
    rd = raw_dir(arm)
    if not os.path.isdir(rd):
        print("ARM", arm, "raw dir missing"); continue
    tix = load_tickets(os.path.join(OUT, {
        "qwen4-ft-short-raw": "live6-ft-short-raw.jsonl",
        "qwen4-ft-full-raw": "live6-ft-full-raw.jsonl",
        "qwen4-base-short-raw": "live5-base-short-raw.jsonl",
        "qwen4-base-full-raw": "live5-base-full-raw.jsonl"}[arm]))
    print("ARM", arm, "| graded tickets:", len(tix), "| raw files:", len([f for f in os.listdir(rd) if f.endswith('.raw.txt')]))
    pc = collections.Counter(); cst = collections.Counter(); corr = []
    lens = []
    grades = collections.Counter()
    for f in sorted(os.listdir(rd)):
        if not f.endswith(".json"): continue
        tid = f[:-5]
        d = json.load(open(os.path.join(rd, f)))
        ra = d.get("raw_answer")
        if ra is None: continue
        lens.append(len(ra))
        pc[protocol_compliance(ra)] += 1
        model = extract_file(ra, "model.vernac")
        rules = extract_file(ra, "model_rules.vernac")
        cs = construct_stats(model, rules)
        for k, v in cs.items():
            if isinstance(v, bool): cst[k + ("_yes" if v else "_no")] += 1
            elif isinstance(v, int) and v: cst[k] += v
        el = first_error_line(d.get("check_output"), model)
        if el and len(corr) < 8:
            corr.append((tid, el[0], el[1]))
        g = tix.get(tid, {}).get("grade")
        grades[g] += 1
    print("  grades(raw run):", dict(grades))
    print("  protocol:", dict(pc))
    import statistics
    if lens:
        print("  raw answer len: avg %d, max %d" % (sum(lens)//len(lens), max(lens)))
    print("  constructs:", dict(cst))
    print("  first-error lines (daemon line -> model source):")
    for tid, ln, src in corr:
        print("    %s L%d: %s" % (tid, ln, src))
    print()
print("DEEP_RAW_DONE")