# Scenario c5: FIFTH SFT generation (Gen 5) - full 50-ticket acceptance, 2026-12-08

## Run

- Model: Qwen4-35B-A3B + LoRA adapter (Gen 5 final_adapter, saved 21:33 UTC)
- Trained on corpus 47f9a667 (manifest 2.37.0-gen5-warm-postgres): 671 exercises,
  Gen-5 mix 566 train / 58 dev samples, incl. the diagnostic-recovery track
  (24 replayed observed error classes, 67 chat records, 16 real warm ScenarioCli
  MCP overlay repair sessions, 2 PostgreSQL integration fixtures). 284 steps,
  2 epochs, train_loss 0.2192, dev eval_loss (Ep2) 0.1625 - clearly better than
  Gen 4 (0.2967 / 0.4774). Training on H200 pod irmm6spxb2zw0i (vc-sft-h200-gen5),
  20:58-21:33 UTC after a tmpfs shard repair (shards 30-32 of the base model
  copy were incomplete from an interrupted session; re-copied and verified).
- Serving: serve-eval3.py on the same pod, port 19123, BARE short context.
- Eval: prod02, eval/runner.py, config qwen4-ft5-short.json, 2 blocks
  (001-025, 026-050) as detached containers vc-ft5-eval-b1/b2, grading through
  the real Vernac 1.0.0 ScenarioCli (docker daemon). One early serving OOM
  (start raced the training process releasing the GPU) resolved on restart;
  eval itself had zero infra incidents.
- Session cost: ~$3.95 GPU (pod stopped 22:52 UTC).

## Result: ft5-short (BARE) 13/50 (26%)

References: ft4-short 10/50 (20%), ft3-short 8/50, ft2-short 3/50,
base-short 2/50, base-full 11/50. First generation to beat base-full.

### Passes (13)

Implementation (11): ev-acc-001-008, 010, 011, 016
- vo-bounds: 001, 002, 003, 004 (4/4; 003 recovered - the ft4 scenario-id
  near-miss is fixed, exact required scenario ids held)
- enum-lifecycle: 005, 006, 007, 008 (4/4, held from Gen 4)
- aggregate-invariant: 010, 011 (2/4, both recovered vs ft4)
- repository-queries: 016 (1/4) - the first repository-queries pass of any
  SFT generation

Verification (2): ev-acc-049, 050 (both invalid-verdicts correct)

### Skill distribution

- vo-bounds 4/4, enum-lifecycle 4/4 (block-1 tickets)
- aggregate-invariant 2/4 (010, 011 pass; 009 and 012 fail - 012 regressed
  pass -> fail on the construct-boundary form)
- repository-queries 1/4 (016), recorded-events 0/4, entity-collections 0/4,
  service-computation 0/4, port-adapter 0/4, rest-errors 0/4,
  permissions-roles 0/4
- repair 0/5 (041-045: the Gen 5 diagnostic-recovery training did not transfer
  to BARE one-shot repair - see raw-analysis-ft5.md section 3.2)
- verification 2/5 (046-048 still invalid-on-valid with invented diagnostics)

### Pair comparison vs ft4-short (10/50)

- Won: 003 (scenario-id exactness), 010, 011 (aggregate-invariant recovered),
  016 (first repository pass)
- Lost: 012 (construct-boundary regression)
- Net +3 tickets.

See raw-analysis-ft5.md for the quantitative failure-class breakdown and the
Gen 6 priorities derived from it.

## Files

- raw/qwen4-ft5-short/: 100 raw captures (50 json results + 50 raw model
  answers, per ticket)
- runs/ft5-short/: both block result files, logs, config and launch scripts

Eval tickets and FROZEN digests untouched.

The 13/50 is a historical run result. See the [cross-run comparability
notes](../../../docs/results.md#gen-5-and-gen-6-model-comparisons) for the
limits of comparisons with the 4B and later Qwen4 runs.
