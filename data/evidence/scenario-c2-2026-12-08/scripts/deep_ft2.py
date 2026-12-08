#!/usr/bin/env python3
"""Deep analysis of the ft2 scenario-c eval (2nd SFT gen, BARE drills), 2026-12-08."""
import json, re, os, collections

OUT = "/w/vc-eval/out"
ARMS = [("qwen4-ft2-short", "live8-ft2-short.jsonl"), ("qwen4-ft2-full", "live8-ft2-full.jsonl")]

def load_tickets(p):
    t = {}
    if not os.path.isfile(p): return t
    for l in open(p):
        if not l.strip(): continue
        r = json.loads(l)
        if "summary" not in r: t[r["id"]] = r
    return t

def protocol_compliance(ra):
    if not ra: return "missing"
    s = ra.strip()
    if s.startswith("```"): return "code-fence"
    try:
        d = json.loads(s)
        if isinstance(d, dict) and ("files" in d or "verdict" in d): return "ok"
        return "json-but-wrong-keys"
    except Exception:
        return "not-json"

def extract_file(ra, suffix):
    if not ra: return None
    try: d = json.loads(ra.strip())
    except Exception: return None
    for p, c in (d.get("files") or {}).items():
        if p.endswith(suffix): return c
    return None

def error_class(ck, model):
    txt = str(ck)
    if "extraneous input '{' expecting {<EOF>" in txt: return "missing-validates-brace"
    if "mismatched input '(' expecting '['" in txt: return "aggregate-behavior-form"
    if "mismatched input '(' expecting {'application'" in txt: return "require-condition-syntax"
    if "mismatched input" in txt: return "mismatched-other"
    if "extraneous input" in txt: return "extraneous-other"
    if "no viable alternative" in txt: return "no-viable-alt"
    if "missing" in txt: return "missing-token"
    if txt.strip() in ("", "{}", '{"diagnostics":[]}'): return "no-diagnostic"
    return "other"

def first_error_line(ck, model):
    m = re.search(r"line.?(\d+).,?.?column.?(\d+)", str(ck))
    if not m or model is None: return None
    lines = model.split("\n")
    ln = int(m.group(1))
    return (ln, lines[ln-1].strip()[:90] if ln <= len(lines) else "?")

print("=" * 100)
for arm, res in ARMS:
    tix = load_tickets(os.path.join(OUT, res))
    rd = os.path.join(OUT, "raw", arm)
    print("ARM %s | graded tickets: %d | raw files: %d" % (arm, len(tix), len([f for f in os.listdir(rd) if f.endswith('.raw.txt')]) if os.path.isdir(rd) else 0))
    if not os.path.isdir(rd):
        print("  raw dir missing"); print(); continue
    pc = collections.Counter(); cst = collections.Counter(); ec = collections.Counter(); corr = []
    lens = []; grades = collections.Counter(); vs = collections.Counter()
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
        cs = {
            "ns_main": bool(model and re.search(r"namespace [a-z][\w.]*;", model)),
            "ns_rules": bool(rules and re.search(r"namespace [a-z][\w.]*;", rules)),
            "value_validates": len(re.findall(r"value [A-Z]\w*\([^)]*\)\s*validates", model or "")),
            "value_brace_no_validates": len([m for m in re.finditer(r"value [A-Z]\w*(\([^)]*\))?\s*\{", model or "") if "validates" not in (model or "")[m.start():m.end()+12]]),
            "enum_ok": len(re.findall(r"value [A-Z]\w*\s*=\s*[A-Z]\w*\s*\|", model or "")),
            "enum_kw": len(re.findall(r"\benum\s+[A-Z]\w*", model or "")),
            "wraps": len(re.findall(r"\bwraps\b", model or "")),
            "aggregate": len(re.findall(r"\baggregate\s+[A-Z]\w*", model or "")),
            "behavior": len(re.findall(r"\bbehavior\s+\w+", model or "")),
        }
        for k, v in cs.items():
            if isinstance(v, bool): cst[k + ("_yes" if v else "_no")] += 1
            elif isinstance(v, int) and v: cst[k] += v
        ck = d.get("check_output")
        ec[error_class(ck, model)] += 1
        el = first_error_line(ck, model)
        if el and len(corr) < 8: corr.append((tid, el[0], el[1]))
        g = tix.get(tid, {}).get("grade")
        grades[g] += 1
    print("  grades:", dict(grades))
    print("  protocol:", dict(pc))
    if lens: print("  raw answer len: avg %d, max %d" % (sum(lens)//len(lens), max(lens)))
    print("  constructs:", dict(cst))
    print("  error classes:", dict(ec.most_common()))
    print("  first-error lines:")
    for tid, ln, src in corr: print("    %s L%d: %s" % (tid, ln, src))
    print()

# pair comparison vs ft1-short and base-short (original runs)
def load_run(p):
    t = {}
    if not os.path.isfile(p): return t
    for l in open(p):
        if not l.strip(): continue
        r = json.loads(l)
        if "summary" not in r: t[r["id"]] = r.get("grade")
    return t
ft2 = load_run(os.path.join(OUT, "live8-ft2-short.jsonl"))
ft1 = load_run(os.path.join(OUT, "live4-ft-short.jsonl"))
bs = load_run(os.path.join(OUT, "live3-base-short.jsonl"))
won_ft1 = [t for t in ft2 if ft2[t] == "pass" and ft1.get(t) != "pass"]
lost_ft1 = [t for t in ft2 if ft2[t] != "pass" and ft1.get(t) == "pass"]
won_bs = [t for t in ft2 if ft2[t] == "pass" and bs.get(t) != "pass"]
lost_bs = [t for t in ft2 if ft2[t] != "pass" and bs.get(t) == "pass"]
print("PAIR ft2-short vs ft1-short: won %s | lost %s" % (won_ft1, lost_ft1))
print("PAIR ft2-short vs base-short: won %s | lost %s" % (won_bs, lost_bs))
print("FT2_DONE")
