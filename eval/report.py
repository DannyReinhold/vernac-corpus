#!/usr/bin/env python3
"""Compare acceptance eval result files across model configurations.

Usage: python report.py --results a.jsonl b.jsonl c.jsonl
Each results file was produced by runner.py for one model config
(the "config" field of each line identifies it; the last line is a summary).
Prints a per-kind and per-skill comparison table.
"""
import argparse, json, collections

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", nargs="+", required=True)
    args = ap.parse_args()
    data = collections.defaultdict(dict)
    for path in args.results:
        for line in open(path):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if "summary" in r or "id" not in r:
                continue
            data[r["config"]][r["id"]] = r
    configs = sorted(data)
    ids = sorted(set(i for c in configs for i in data[c]))
    print("tickets:", len(ids), "configs:", configs)
    for kind in ("implementation", "repair", "verification"):
        print("\n== kind:", kind)
        sel = [i for i in ids if data[configs[0]].get(i, {}).get("kind") == kind]
        for c in configs:
            p = sum(1 for i in sel if data[c].get(i, {}).get("grade") == "pass")
            print("  %-24s %d/%d" % (c, p, len(sel)))
    print("\n== per skill")
    skills = sorted(set(data[configs[0]].get(i, {}).get("skill", "?") for i in ids))
    for s in skills:
        sel = [i for i in ids if data[configs[0]].get(i, {}).get("skill") == s]
        row = [s]
        for c in configs:
            p = sum(1 for i in sel if data[c].get(i, {}).get("grade") == "pass")
            row.append("%s %d/%d" % (c.replace("qwen4-", "").replace("-short", "-s").replace("-full", "-f"), p, len(sel)))
        print("  " + " | ".join(row))

if __name__ == "__main__":
    main()
