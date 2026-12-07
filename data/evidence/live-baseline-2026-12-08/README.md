# Live-Baseline 2026-12-08 (Qwen4-35B-A3B Base, 50 Eval-Tickets)

Baseline runs of the frozen eval set (eval/, record mode) against the UNFINETUNED
Qwen4-35B-A3B base model, graded by the real Vernac 1.0.0 daemon (check + scenarios).

Two context configurations:

- qwen4-base-full: full role contract + vernac reference + syntax reference in the prompt
  (the same context the one-shot-eval-protocol records train). Result: 11/50 passed (22%).
- qwen4-base-short: no language reference, short context. Result: 2/50 passed (4%).

Per-ticket records (id, kind, skill, grade, check_exit/verdict, seconds) in
qwen4-base-full.jsonl / qwen4-base-short.jsonl; comparison via eval/report.py in
report.txt. Raw run transcripts and workspaces remain on the eval host.

Honest notes:
- The short-config failures are dominated by daemon syntax errors ("mismatched input",
  "extraneous input"): without the reference the base model writes invalid Vernac.
  This is a legitimate baseline result, not an infrastructure problem.
- The two passes in BOTH configs are verification tickets with expected verdict
  "invalid" (the base model says "invalid" to everything, which happens to be right
  for these two).
- Scenario c (finetuned model, short context) remains open until the SFT run; the
  hypothesis is that fine-tuning moves the short-context result close to the
  full-context baseline and beyond.
