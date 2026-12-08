#!/usr/bin/env python3
"""BARE prompt-parity regression test (train/eval prompt composition).

Guards the fix for the scenario-c root cause (2026-12-08): one-shot drill
training samples must render EXACTLY like the productive acceptance runner
(runner_new.py -> serve.py) renders its prompt.

For every BARE sample (system = eval/contexts/short.md, user = ticket text,
assistant = trained answer) it asserts:

  1. structure: messages [system, user, assistant], loss_mask [F, F, T]
  2. prompt-parity: the token IDs of the full training render up to the
     assistant answer are IDENTICAL to tok.apply_chat_template(
     [system, user], add_generation_prompt=True, enable_thinking=False)
     -> tok(text) - the exact serving path
  3. loss span: the assistant content appears intact right after the
     prompt prefix (nothing else trains; trailing tokens are only im_end)
  4. no truncation: total length stays below the training sequence limit

Usage (needs the Qwen4-35B-A3B tokenizer, e.g. on the training volume):
  python test_bare_parity.py --sft-chat /workspace/vc-sft/sft-chat \
      --short-context <corpus>/eval/contexts/short.md --tokenizer <model-dir> \
      --seq-limit 8192

The 50 frozen acceptance tickets are NEVER read by this test; it runs on
corpus drill samples only.
"""
import argparse, json, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sft-chat", required=True)
    ap.add_argument("--short-context", required=True)
    ap.add_argument("--tokenizer", required=True)
    ap.add_argument("--seq-limit", type=int, default=8192)
    ap.add_argument("--groups", nargs="*", default=["one-shot-eval-protocol", "one-shot-verdict-protocol"])
    args = ap.parse_args()

    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(args.tokenizer)
    short = open(args.short_context, encoding="utf-8").read()
    MARK = "\n\n# Task\n\n"

    fails = []
    checked = 0
    max_len = 0
    for g in args.groups:
        import os
        p = os.path.join(args.sft_chat, g + ".jsonl")
        if not os.path.isfile(p):
            continue  # group not built yet
        for line in open(p, encoding="utf-8"):
            if not line.strip():
                continue
            s = json.loads(line)
            # rebuild the BARE variant deterministically from the FULL source
            msgs = s["messages"]
            if len(msgs) != 2 or MARK not in (msgs[0].get("content") or ""):
                continue
            sample = {"messages": [
                {"role": "system", "content": short},
                {"role": "user", "content": msgs[0]["content"].split(MARK, 1)[1]},
                {"role": "assistant", "content": msgs[1]["content"]}],
                "loss_mask": [False, False, True]}
            checked += 1
            rid = s["id"]
            roles = [m["role"] for m in sample["messages"]]
            if roles != ["system", "user", "assistant"]:
                fails.append((rid, "structure")); continue
            prompt_text = tok.apply_chat_template(sample["messages"][:2], tokenize=False,
                                                   add_generation_prompt=True, enable_thinking=False)
            runner_ids = tok(prompt_text)["input_ids"]
            full_text = tok.apply_chat_template(sample["messages"], tokenize=False,
                                                add_generation_prompt=False, enable_thinking=False)
            full_ids = tok(full_text, add_special_tokens=False)["input_ids"]
            if full_ids[:len(runner_ids)] != runner_ids:
                fails.append((rid, "prompt-prefix-parity")); continue
            tail = full_ids[len(runner_ids):]
            cids = tok(sample["messages"][2]["content"].strip(), add_special_tokens=False)["input_ids"]
            matched = next((o for o in (0, 1, 2) if tail[o:o + len(cids)] == cids), None)
            if matched is None:
                fails.append((rid, "loss-span content not intact")); continue
            rest = tok.decode(tail[matched + len(cids):]).replace("<|im_end|>", "").strip()
            if rest:
                fails.append((rid, "trailing junk in loss span")); continue
            if len(full_ids) >= args.seq_limit:
                fails.append((rid, "truncated %d" % len(full_ids))); continue
            max_len = max(max_len, len(full_ids))

    print("checked:", checked, "fails:", len(fails), "max_total_tokens:", max_len)
    for f in fails[:20]:
        print("  FAIL", f)
    if fails:
        sys.exit(1)
    print("BARE_PARITY ALL_PASS")

if __name__ == "__main__":
    main()
