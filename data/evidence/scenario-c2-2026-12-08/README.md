# Scenario C2 evidence — 2nd SFT generation (BARE drills), 2026-12-08

Raw and comparison data for the scenario-c acceptance run of the SECOND
fine-tuned adapter (final_adapter, 2026-12-08 13:34 UTC, "ft2" / qwen4-ft2),
trained on corpus HEAD 831e0610 (manifest 2.28.6) with the BARE drill
variants and error-class drills, 193 train / 12 dev samples, 6 groups.

## Eval

- ft2-short (BARE/short context, 50 tickets): **3/50 pass (6%)** —
  passes on ev-acc-046/047/048 (verification verdicts).
- ft2-full: ABORTED after 8 tickets (0/8) by decision — the full arm was
  cut for cost; the partial 8-ticket data is included as-is.
- Serving: RunPod pod egwibcuag6sniy (H200), transformers + PEFT
  merge_and_unload from tmpfs, tokenizer-compat, enable_thinking=False,
  port 19123 via RunPod proxy; identical grading path as scenario c
  (prod02 runner_new.py, real Vernac 1.0.0 daemon check/test).

## References (previous runs, same 50 tickets)

| arm            | pass  |
|----------------|-------|
| ft2-short      | 3/50  |
| ft1-short      | 1/50  |
| base-short     | 2/50  |
| ft1-full       | 5/50  |
| base-full      | 11/50 |

Pair ft2-short vs ft1-short: won 046/047/048, lost 049.
Pair ft2-short vs base-short: won 046/047/048, lost 049/050.

## Core findings (deep-analysis-ft2.txt)

- The invented brace grammar is GONE: value X(...) validates appears 29x,
  value-with-brace-without-validates only 2x (was 18x in the ft1 raw run),
  correct enum form 7x. Protocol compliance 50/50, namespace present 45/50
  (5 tickets regressed on namespace vs the ft1 raw sample).
- New dominant failure class: aggregate/behavior syntax
  ("mismatched input '(' expecting '['", 24x) — aggregates 29x and
  behaviors 40x were attempted but in a wrong form. Remaining classes:
  misc mismatched 16x, require-condition chaining 3x, missing validates 2x.
- NOTE: 'self string' / 'self int' component accesses are VALID Vernac and
  were NOT the failure cause (initial misdiagnosis corrected against the
  daemon outputs).
- Conclusion: the BARE drill approach works (prompt-format coupling broken,
  short-context quote above both ft1 and base). Next corpus batch should
  target: aggregate/behavior forms, validates-keyword reliability, and
  require condition syntax — not more intValue drills.

## Layout

- runs/      result jsonl + logs + configs + driver script
- raw/       per-ticket raw captures (model answer, parsed answer, full
             check/test daemon output) for both arms
- scripts/   deep_ft2.py (analysis) and serve-eval3.py (serving endpoint)
- deep-analysis-ft2.txt — full generated report

Eval tickets and FROZEN digests are untouched by this evidence.
