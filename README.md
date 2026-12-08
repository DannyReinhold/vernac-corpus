# vernac-corpus

An open, daemon-verified corpus of Vernac modeling tasks, golden solutions,
SFT training data and acceptance-eval evidence for training and evaluating
language models on [Vernac 1.0.0](https://vernac.org).

- Project and language reference: **[vernac.org](https://vernac.org)**
- Vernac compiler / runtime repository:
  **[DannyReinhold/vernac](https://github.com/DannyReinhold/vernac)**

Licensed under Apache 2.0 (code and data).

## What this repository is for

1. **Syntax fluency**: models write idiomatic Vernac 1.0.0 without syntax errors.
2. **Tool fluency**: models drive the warm `vernac` daemon effectively
   (incremental compile, scenario runs, error iteration).
3. **Safe operations**: models treat Flyway migrations, backfills and event
   delivery with the care the contracts demand.
4. **DDD quality**: ubiquitous language, real invariants, useful scenarios.

The corpus feeds a LoRA fine-tuning track that produces a Vernac domain
model (base: Qwen4-35B-A3B). Every training record is verified against the
real Vernac 1.0.0 daemon; every generation is graded on 50 frozen
acceptance tickets against the same daemon. Nothing is judged by
"looks right".

## Layout

```
data/        the corpus: train/, reference/, evidence/ (all acceptance runs,
             raw captures and analyses), manifest.json (provenance ledger)
tasks/       one folder per task: task.json (prompt, spec, difficulty, checks)
solutions/   golden solutions, one folder per task, verified against the daemon
traces/      SFT traces (JSONL): prompt -> steps -> daemon interactions -> result
checks/      how a solution is verified (daemon as the only oracle)
harness/     corpus gates + SFT export/converter (validate.py, export_sft.py,
             sft_converter.py and their regression tests)
training/    the complete LoRA training stack (pipeline, launcher, training
             loop, serving) used for generations ft1..ft4 on an H200
eval/        the acceptance eval harness: runner.py, contexts/, tickets/ (the
             50 frozen tickets), model-configs, report.py
schema/      JSON Schema for task.json and the trace format
docs/        authoring guide, anonymization review, trace format, metrics,
             training plan, H200/RunPod setup guide, results overview
```

## The one rule

**A task only counts if its golden solution is green against the Vernac 1.0.0
daemon** (compiler check plus scenario run). No solution is accepted on
"looks right".

## Data hygiene (non-negotiable)

All tasks are invented. They must contain **no** personal data, credentials,
usernames, real IDs, internal project names, private URLs or paths. See
[docs/anonymization-review.md](docs/anonymization-review.md); a completed
review checklist is part of every task and every release. No secrets or
non-public host paths are committed; serving/eval credentials are passed
via environment variables.

## Splits

Task folders carry an explicit `split` field (`train` / `dev` / `test`).
Splits are honest: no task appears in more than one split, and near-duplicate
tasks are assigned to the same split. The 50 frozen acceptance tickets
(`eval/tickets/ev-acc-001..050`) are disjoint from all training namespaces
and never used as training data.

## Training and acceptance

For comparable model runs, use the [paired fine-tuning benchmark](docs/paired-benchmark.md).

Use the [Gen 5 preparation, training and acceptance commands](docs/round5.md).
They record the exact train/dev inputs and keep the first-attempt and
diagnostic-recovery scores visible separately. The current implementation pack adds
[new exercises and executed checks across the seven hard-skill families](data/evidence/gen6/).

## Honest results so far

All numbers are full 50-ticket acceptances against the real daemon (BARE
short context unless noted). See [docs/results.md](docs/results.md) for the
per-generation breakdown and the raw evidence.

| Run | Score |
|---|---|
| base-full (reference context) | 11/50 |
| base-short | 2/50 |
| ft1-short | 1/50 |
| ft2-short | 3/50 |
| ft3-short | 8/50 |
| ft4-short (Gen 4, current) | 10/50 |

Current strengths: value-object bounds, enum lifecycles, small aggregates,
protocol/namespace compliance. Current honest gaps: repository queries,
recorded events, entity collections, service computation, port/adapter,
rest errors, permissions/roles (0/28 at Gen 4), verdict calibration on
valid workspaces, and multi-construct repair tickets. The Gen 5 preparation and evaluation changes address evidence from the
[Gen 4 raw analysis](data/evidence/scenario-c4-2026-12-08/raw-analysis-ft4.md).

## Status

Active single-maintainer research project. The corpus is complete through
manifest 2.35.0 (645 exercises, 42 reference runs, ~190 daemon-verified
drill families); generations ft1..ft4 have been trained and graded; the
next step is the Gen-5 drill plan above. Expect the repository to evolve.
