# Scenario C3 — SFT Generation 3 Eval (2026-12-08)

Third SFT adapter (final_adapter Gen 3) evaluated on the FULL 50 frozen acceptance tickets, BARE (short) context only.

## Setup
- Training: corpus HEAD 2ee9438f (manifest 2.32.0-axiomant-verdict), 419 samples (train 405 / dev 14), 204 steps, 2 epochs, LoRA r=16, seq 8192, train_loss 0.3571, dev eval ep1 0.6167 -> ep2 0.5582 (ep2 wins).
- Serving: H200 pod, transformers bf16 + merged adapter, OpenAI-compatible endpoint, temperature 0.2, max_tokens 16384, thinking off.
- Grading: real Vernac 1.0.0 daemon (ScenarioCli check+test) per ticket. No LLM judge.

## Runs (3 blocks, all tickets exactly once)
1. runs/live9-ft3-short.jsonl — quick subset ev-acc-001..010, 041, 042, 046-048 (started as 15-ticket quick eval, extended to full suite on request).
2. runs/live9b-ft3-short.jsonl — remaining 35 tickets (011-040, 043-045, 049, 050).
3. runs/live9c-ft3-short.jsonl — repair re-run of the 4 tickets lost to the serving-restart infra incident (042, 046-048).

## Result: 8/50 (16%)
- References: ft2-short 3/50 (6%), base-short 2/50 (4%), base-full 11/50 (22%).
- Passes: ev-acc-001/003/004 (vo-bounds), 005/007 (enum-lifecycle), 009 (aggregate-invariant), 049/050 (verification).
- First generation with REAL implementation passes under the BARE harness.
- Skill distribution: vo-bounds 3/8, enum-lifecycle 3/8, aggregate-invariant 2/6; ZERO passes in repository-queries, recorded-events, entity-collections, service-computation, port-adapter, rest-errors, permissions-roles (0/28); repair 0/5; verification 2/5.

## Deep analysis (see deep-analysis-ft3.txt)
- Failure classes on multi-construct tickets (raw captures in raw/qwen4-ft3-short/): aggregate brace form `aggregate X(...) list Y { behavior {...} }` instead of `behavior {...} list Y;`, invented keywords (`modifies`, `modify self f = v`, `query` instead of `find`), header confusion (`mismatched ';' expecting '{'`), Java bodies without `java { }` marker.
- Simple constructs are clean: brace invention on value/enum eliminated (the ft1/ft2 dominant class).
- Verdict regression: ft3 declares the three valid verification tickets 046-048 invalid with invented root causes (ft2 passed exactly those). Calibration flipped from under- to over-skeptical.
- Hypothesis: langcover drills teach constructs in isolation (mini workspaces); construct COMBINATION in long answers remains untrained, letting the base prior resurface on complex tickets.

## Infra incident (documented honestly)
- ev-acc-042 triggered a runaway generation (>6 min, Cloudflare 524 cascade). Serving was restarted; tickets 042, 046-048 in block 1 failed with HTTP 502 as artifacts (grade "fail", reason "live error" — NOT model verdicts). Block 3 re-ran all four: 042 = real daemon fail, 046-048 = real verdict fails.
- Serving showed a causal_conv1d kernel fallback warning (slower, not incorrect).

## Cost
- Session 15:56-17:55 UTC on H200 ($5.29/h) ~= $10.60 total for training + full 50-ticket acceptance. Eval tickets and FROZEN digests untouched.
