# Scenario C evidence — Qwen4-35B-A3B base vs. SFT adapter, 2026-12-08

Raw and comparison data for all scenario-c acceptance runs on the 50 frozen
eval tickets (ev-acc-001..050), graded by the real Vernac daemon on prod02,
model served on a RunPod H200 pod (vc-serve-h200, fou1u545uexequ, vLLM,
enable_thinking=False, endpoint merged adapter via serve.py transformers+PEFT
merge_and_unload).

## Arms

Original runs (full run set, complete):
- ft-full     (live4): 5/50 pass, compile(impl+repair) 2/45
- ft-short    (live4): 1/50 pass, compile 0/45
- base-full   (live3): 11/50 pass, compile 11/45
- base-short  (live3): 2/50 pass, compile 0/45

Raw-capture repetition runs (runner_new.py patched to also persist the raw
model answer and the full check/test daemon output per ticket):
- ft-short-raw    (live6): 37/50 completed, 0 passes — ABORTED for cost
- base-short-raw  (live5): 50/50 completed, 2 passes
- base-full-raw   (live5): 23/50 completed, 7 passes — ABORTED for cost
- ft-full-raw     (live6): not started — ABORTED for cost

The raw arms were aborted mid-run on 2026-12-08 ~12:25 UTC to stop the
RunPod pod cost (~$5.29/h); the pod was stopped afterwards. Partial counts
are final for the tickets listed in the corresponding jsonl.

## Stochastic note (original vs. raw repetition)

The raw repetition arms are INDEPENDENT sampling runs, not replays: the same
model+config can pass a different subset of tickets purely by sampling
variance. Compare only aggregates, not per-ticket grades, e.g. base-short
2/50 (original) vs. 2/50 (raw), base-full 11/50 vs. 7/23 (~30%, still
compatible with 22% at this sample size), ft-short 1/50 vs. 0/37.

## Core findings (deep-analysis.txt)

- The ft adapter reliably learned protocol compliance and namespace
  placement (ft-short-raw: 37/37 ok, namespaces present in both files in
  every ticket) — the dominant base-short failure class is fixed.
- But under the BARE (short-context) harness prompt the ft model invents a
  brace-style construct grammar: `value X {`, `value X wraps string {`,
  `enum X {`, `aggregate X {` (first daemon error almost always line 3).
  The correct construct syntax is only reproduced when the FULL drill prompt
  format is present (prompt-format overfitting).
- Root-cause in the training mix: correct `value X(...) validates` appears
  124x in loss spans, but the unnamed-int component form (`self intValue`)
  only 5x.

## Layout

- runs/      jsonl results + logs of all 6 executed arms (live3..live6)
- runs/configs/  model/serving configs used per arm
- raw/       per-ticket raw captures of the repetition arms:
             <arm>/<ticket>.json (parsed + grades + full check/test daemon
             output) and <arm>/<ticket>.raw.txt (raw model answer)
- scripts/   analysis scripts (deep_raw.py, analyze_evals.py,
             final_report.py) and the live-run driver scripts used on prod02
- report.txt / deep-analysis.txt / analyze-evals.txt — generated reports

Eval tickets and FROZEN digests are untouched by this evidence.
