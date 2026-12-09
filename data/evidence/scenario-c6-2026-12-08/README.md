# Scenario c6: SIXTH SFT generation (Gen 6) - 50-ticket acceptance + partial warm probe, 2026-12-08/09

## Run

- Model: Qwen4-35B-A3B + LoRA adapter (Gen 6 final_adapter, run7, saved 23:48 UTC)
- Trained on corpus 54a5c0b5 (manifest 2.40.0-grounded-closure): 763 exercises,
  Gen-6 mix 708 train / 58 dev samples, incl. gen6_hard_skill_implementations (42,
  7 domains / 21 shapes), benchmark_red_green_repairs (14), benchmark_extra_repairs
  (8, BARE), benchmark_paired_verdicts (28, BARE verdict calibration). 354 steps,
  2 epochs, train_loss 0.1891, dev eval_loss Ep1 0.1720 / Ep2 0.1405 (Gen 5:
  0.2192 / 0.1625). Training on H200 pod o92cmw2s6fu9lf (vc-sft-h200-gen6),
  23:03-23:48 UTC, 41 min. Boot fixes required on the fresh pod: pip install -U
  triton 3.9.0 (image ships broken 3.3.0), pip install peft trl,
  HF_HOME=/root/hfhome export for the offline kernel cache; tmpfs copy had to
  exclude a stale 12G .cache inside the model dir; all 33 shards verified
  byte-exact against the source before training started.
- Serving: training/serve_eval.py on the same pod, port 19123, BARE short context,
  adapter from run7/final_adapter (sha256 3ec97f81127c1896fab2a4a66f84ffdbf29ec37cc
  18f983eaacad868c37c05a4). ft5 adapter kept as run/final_adapter-v5-sft5.
- Eval: prod02, eval/runner.py (byte-identical to repo HEAD), config
  qwen4-ft6-short.json, 2 blocks (001-025, 026-050) as detached containers
  vc-ft6-eval-b1/b2, --repair-turns 1 --verification-evidence (first Gen measured
  with a repair round; grading through the real Vernac 1.0.0 ScenarioCli daemon).
  Zero infrastructure errors in both blocks.

## Result: ft6-short (BARE, final grades incl. 1 repair turn) 16/50 (32%)

First-attempt (comparable to earlier generations' single-shot grading): 15/50.
The single repair-converted ticket was ev-acc-030 (hard skill, first attempt
fail, fixed with daemon feedback). No ticket regressed due to a repair turn.

References: ft5 13/50, ft4 10/50, ft3 8/50, ft2 3/50, ft1 1/50, base-short 2/50,
base-full 11/50; qwen3-4b-v2 (same corpus, Gen-6 harness) 23/50.

### Passes (16, final)

- vo-bounds: 003 (1/4 - regression from ft5's 4/4)
- enum-lifecycle: 005, 006, 007, 008 (4/4, held)
- aggregate-invariant: 010 (1/4 - lost 011)
- recorded-events: 013, 015 (2/4 - NEW, ft5 had 0/4)
- repository-queries: 0/4 (lost 016, ft5's only repo pass)
- hard skills (026-040): 030 (1/15 - first hard-skill pass of any SFT generation)
- repairs (041-045): 041, 043, 044, 045 (4/5 - ft5 had 0/5 and actively made
  workspaces worse)
- verdicts: 046, 047, 048 (3/3 - ft5 failed all three with false-invalid verdicts)
- verification (049, 050): 0/2 - LOST, both false-valid verdicts on genuinely
  broken models (049: missing mut on aggregate field, 050: syntax error)

## Warm probe (aborted)

A second eval with --warm --repair-turns 1 (persistent ScenarioCli MCP session
per implementation/repair ticket, docker-based daemon.mcp_argv) was aborted by
decision after 13 tickets: 3/7 warm vs 4/7 cold (block 1), 0/6 warm vs 1/6 cold
(block 2). Early indication: the persistent session did not help and may have
hurt (006 and 030 flipped pass -> fail). See runs/ft6-warm/ABORT.md and
raw/qwen4-ft6-warm-repair1/. The cold run remains the canonical measurement.

## Layout

- raw/qwen4-ft6-short-repair1/: 100 per-ticket captures (prompt, system context,
  raw model answer, parsed answer, attempts incl. repair turn, daemon check/test
  outputs)
- raw/qwen4-ft6-warm-repair1/: partial warm captures (28 files, aborted)
- runs/ft6-short/: results jsonl + logs (both blocks), config, scripts, train/
  (run.json, loss-history.txt)
- runs/ft6-warm/: partial results, config, ABORT.md
- raw-analysis-ft6.md: detailed findings (see top-level file)
