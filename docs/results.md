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

## Gen 5 and Gen 6 model comparisons

These are observed scores from individual runs. The shared ticket set
allows ticket-level analysis. Comparisons across these runs have differing
or incompletely recorded training and serving/evaluation conditions.

| Model and run | Score | Protocol and evidence |
|---|---:|---|
| Qwen4-35B-A3B Gen 5 | 13/50 | Historical SHORT run. [Results and diagnostics](../data/evidence/scenario-c5-2026-12-08/) |
| Qwen3-4B-Instruct-2507 v1 (Gen 5) | 16/50 | SHORT, historical runner. [Evaluation](../train/runs/qwen3-4b-instruct-2507/eval/) and [training metadata](../train/runs/qwen3-4b-instruct-2507/run.json) |
| Qwen3-4B-Instruct-2507 v2 (Gen 6 corpus work; run directory calls the pipeline gen5) | 23/50 | SHORT, 23 first-attempt passes, zero repair turns, zero infrastructure errors, runner with grounded verification. [Per-ticket grades, raw responses and diagnostics](../train/runs/qwen3-4b-instruct-2507/eval-v2/) |
| Qwen4-35B-A3B Gen 6 | Pending checked-in results | Record the actually executed protocol alongside the result. |

Gen 5 lacks matched end-to-end execution records for both models. For Gen 6,
the shared 708/58 split was prepared for both native tokenizers, but the
4B evaluation was run outside the paired warm protocol. Shared preparation
and equal planned step counts are insufficient to establish execution parity.
These results do not isolate model size, corpus changes, or the effect of
warm recovery. A one-shot repair ticket starts with defective files and is
distinct from a follow-up that repairs the worker's own failed answer.
See the [paired benchmark protocol](paired-benchmark.md) for controlled runs.

## 4B v5 ticket reconciliation

The checked-in v5 result records give cold 22/50 (13 implementation,
5 repair, 4 blind verification) and warm 25/50 (18 implementation,
5 repair, 2 blind verification). Warm starts at 22/50 and recovers
026, 031 and 038. Both arms label all five evidence-assisted verdicts
correctly. This corrects the inconsistent interim cold implementation
subtotal. See the [v5 logs](../train/runs/qwen3-4b-instruct-2507/eval-v5/).

Against v4 cold, v5 gains 031, 044 and 046–048, and loses 009, 011,
012, 029, 038, 039 and 049. Aggregate invariants and permission
implementations drop to 0/4 in this cold run. Warm recovers two
permission passes by the end, one of them after feedback. These
are observed ticket moves between historical runs, not an isolated
causal estimate. Use the [controlled next-run workflow](next-run.md)
for new comparisons.
