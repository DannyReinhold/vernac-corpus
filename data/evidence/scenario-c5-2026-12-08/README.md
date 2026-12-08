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
base-short 2/50, base-full 11/50.

### Passes (13)

Implementation (11): ev-acc-001, 002, 003, 004, 005, 006, 007, 008, 010, 011, 016
- vo-bounds: 001, 002, 003, 004 (003 recovered - ft4 lost it to a paraphrased
  scenario id; exact scenario-id naming held this time)
- enum-lifecycle: 005, 006, 007, 008 (full sweep, held from Gen 4)
- aggregate-invariant: 016 (new pass; ft4 lost 009 and 012 this generation:
  009 construct-boundary regression persisted, 012 regressed pass -> fail)
- repository-queries: 010, 011 pass for the first time (ft4: 0/4 domain)

Verification (2): ev-acc-049, 050 (both invalid-verdicts correct)

### Skill distribution

- vo-bounds 4/8, enum-lifecycle 4/8, aggregate-invariant 1/6 (016; 009/012 fail)
- repository-queries 2/4 (010, 011 NEW) - first hard-skill domain passes ever
- recorded-events 0/4, entity-collections 0/4, service-computation 0/4,
  port-adapter 0/4, rest-errors 0/4, permissions-roles 0/4
- repair 0/5 (unchanged: 041-045 all daemon-check fails - the Gen 5
  diagnostic-recovery training did NOT transfer to the BARE repair tickets)
- verification 2/5 (046-048 still invalid-on-valid; calibration unchanged)

### Pair comparison vs ft4-short (10/50)

- Won: 003 (scenario-id near-miss -> pass), 010 (fail -> pass), 011 (fail -> pass),
  016 (fail -> pass)
- Lost: 012 (pass -> daemon-check fail)
- Net +3 tickets.

### Notable failure classes

- ev-acc-038: parse error (json escape) - malformed JSON output, protocol-level
- verdicts 046-048: invalid-on-valid persists (over-sceptical calibration)
- repairs 041-045: unchanged despite the diagnostic-recovery focus of Gen 5

## Files

- raw/qwen4-ft5-short/: 100 raw captures (50 json results + 50 raw model
  answers, per ticket)
- runs/ft5-short/: both block result files, logs, config and launch scripts

Eval tickets and FROZEN digests untouched.
