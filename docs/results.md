# Results overview (honest, complete)

All runs are the FULL 50 frozen acceptance tickets (eval/tickets,
ev-acc-001..050), graded by the real Vernac 1.0.0 daemon (model check +
scenario test). "short" = BARE context (no Vernac language reference),
which is the deployment target; "full" includes the reference.

## Generations

| Run | Score | Evidence |
|---|---|---|
| base-full (not fine-tuned, reference context) | 11/50 (22%) | data/evidence/live-baseline-2026-12-08/ |
| base-short | 2/50 (4%) | data/evidence/live-baseline-2026-12-08/ |
| ft1-short (Gen 1) | 1/50 | data/evidence/scenario-c-2026-12-08/ |
| ft2-short (Gen 2, BARE drills) | 3/50 | data/evidence/scenario-c2-2026-12-08/ |
| ft3-short (Gen 3, langcover + BARE) | 8/50 (16%) | data/evidence/scenario-c3-2026-12-08/ |
| ft4-short (Gen 4, composition/repair/verdict drills) | 10/50 (20%) | data/evidence/scenario-c4-2026-12-08/ |

## What each generation taught us

- **Gen 1 (1/50):** the adapter learned protocol compliance and namespace
  placement (37/37 raw answers parsed, namespaces correct) but had only
  seen FULL-context drills; under the BARE eval prompt it fell back into an
  invented brace-style grammar. Fix: BARE drill variants (prompt parity).
- **Gen 2 (3/50):** brace invention eliminated; new dominant failure was
  aggregate/behavior syntax. Verification verdicts passed (046-048) but
  calibration then flipped over-sceptical in later generations.
- **Gen 3 (8/50):** first real implementation passes (vo-bounds, enum,
  small aggregates). 0/28 on the seven specialized domains; multi-construct
  tickets cascaded into placement errors. One infra incident (runaway
  generation) - repaired, all artifacts documented.
- **Gen 4 (10/50):** enum-lifecycle full sweep in block 1, vo-bounds and
  aggregate-invariant stabilized. Same 0/28 on the specialized domains -
  proven to be a corpus-coverage problem: the corpus teaches repository
  syntax in a form the daemon grammar does not accept. Cleanest run: no
  502s, no runaways. Verdict calibration still not transferred to BARE
  context. Near-misses documented (scenario-id naming, one semantic
  boundary).

## Where the ceiling is

The corpus method is validated: passes appear exactly where
daemon-verified drill packs exist. The Gen-5 plan (specialized-domain
drill packs, scenario-id exactness, BARE verdict recalibration,
multi-construct repairs) is quantified in
[data/evidence/scenario-c4-2026-12-08/raw-analysis-ft4.md](../data/evidence/scenario-c4-2026-12-08/raw-analysis-ft4.md).
Every failed claim in earlier releases that we found has been documented
in place (see data/README.md, corpus review sections) rather than deleted.
