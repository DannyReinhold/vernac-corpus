# Scenario c4: FOURTH SFT generation (Gen 4) - full 50-ticket acceptance, 2026-12-08

## Run

- Model: Qwen4-35B-A3B + LoRA adapter (Gen 4 final_adapter, saved 18:45 UTC)
- Trained on corpus ad841618 (manifest 2.34.0-composition-gen4): 645 exercises,
  incl. the new gen4 packs (composition 56, repairs 43, verdicts 56,
  compiler_repair_bare 16). Pretokenized 567 train / 14 dev samples, 284 steps,
  2 epochs, train_loss 0.2967, dev eval_loss (Ep2) 0.4774 - both clearly better
  than Gen 3 (0.3571 / 0.5582). Training on H200 pod egwibcuag6sniy, 18:10-18:45 UTC.
- Serving: serve-eval3.py on the same pod, port 19123, BARE short context.
- Eval: prod02, runner_new.py, config qwen4-ft4-short.json, 2 blocks
  (001-025, 026-050) in one detached container (ft4-eval), grading through the
  real Vernac 1.0.0 ScenarioCli (docker daemon). No infra incident this time:
  zero 502s, zero runaway generations, no repairs needed.

## Result: ft4-short (BARE) 10/50 (20%)

References: ft3-short 8/50 (16%), ft2-short 3/50, base-short 2/50, base-full 11/50.

### Passes (10)

Implementation (8): ev-acc-001, 002, 004, 005, 006, 007, 008, 012
- vo-bounds: 001, 002, 004
- enum-lifecycle: 005, 006, 007, 008 (full sweep of the enum tickets in block 1)
- aggregate-invariant: 012

Verification (2): ev-acc-049, 050 (both invalid-verdicts correct, as in Gen 3)

### Skill distribution

- vo-bounds 3/8 (002/003 flip vs Gen 3)
- enum-lifecycle 4/8 -> up from 3/8 (+006, +008)
- aggregate-invariant: 012 new pass, 009 regressed (net same count)
- repository-queries 0/4, recorded-events 0/4, entity-collections 0/4,
  service-computation 0/4, port-adapter 0/4, rest-errors 0/4,
  permissions-roles 0/4 -> unchanged 0/28
- repair 0/5 (unchanged)
- verification 2/5 (unchanged: 046-048 still invalid-on-valid)

### Pair comparison vs ft3-short (8/50)

- Won: 002 (syntax fail -> pass), 006 (fail -> pass), 008 (fail -> pass), 012 (fail -> pass)
- Lost: 003 (pass -> near-miss fail), 009 (pass -> syntax fail)
- Net +2 tickets.

## Near-misses worth noting

- ev-acc-003: check valid, ALL FOUR scenarios PASSED, but the model named one
  scenario "rejectsBlankLockerCount" instead of the required "rejectsBlankLockerCode"
  - a pure scenario-id naming miss, semantically green.
- ev-acc-010: check valid (Gen 3 failed check), 2/3 scenarios PASSED, only
  acceptsSafeForce FAILED - one semantic boundary off.
- ev-acc-046-048: verdicts still invalid-on-valid (over-sceptical calibration
  persisted despite 56 balanced gen4 verdict drills).

## Dominant failure classes (from check_tail diagnostics)

1. repository find grammar: "missing 'for'", "mismatched input ... expecting 'for'"
   (013/014/015/016/021/037/039/040)
2. port/adapter section grammar: extraneous 'configuration', "missing '(' at 'uses'",
   "mismatched input 'int' expecting {'configuration','behavior','rest','mapping','schema'}"
   (029/030/031/032/038/039/040)
3. aggregate/behavior body placement: "mismatched input 'retire' expecting
   {'}','java','public','private','read','modify'}", extraneous input at top
   level after a construct body (016/021/023/025/026/028/035)
4. Unmarked Java-style bodies: "Use Vernac syntax or mark Java explicitly with java { ... }"
   (022/027/033)
5. Native usecase/service syntax: "mismatched input '(' expecting {'{','java','implemented','vernac'}"
   (025/032/037)
6. Scenario id naming (003) and one semantic boundary (010).

Classes 1, 2 and 5 are exactly the language areas with no dedicated
daemon-verified drill pack in the corpus yet.

## Consequence for Gen 5

Same method that worked for composition/repairs this generation, applied to the
uncovered domains: daemon-verified drills for repository queries (with the exact
find-for grammar), port/adapter configuration, permissions/roles, service/usecase
native syntax, recorded events with emits, entity collections, rest errors - plus
verdict calibration drills whose valid cases dominate the 046-048 failure mode.

## Files

- runs/: per-ticket grades (live10 block 1, live10b block 2) + block logs
- runs/configs/qwen4-ft4-short.json: eval config (identical daemon commands as scenario c3)
- runs/scripts/livetest10-ft4.sh: the two-block runner script
- raw/: per-ticket raw model answers (.json merged records + .raw.txt)
- deep-analysis-ft4.txt: failure-class breakdown

Eval tickets and FROZEN digests untouched.
