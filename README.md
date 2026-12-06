# vernac-corpus

An open, daemon-verified corpus of Vernac modeling tasks, golden solutions and
SFT traces for training and evaluating language models on
[Vernac 1.0.0](https://github.com/DannyReinhold/vernac).

Licensed under Apache 2.0 (code and data).

## Goals

1. **Syntax fluency**: models write idiomatic Vernac 1.0.0 without syntax errors.
2. **Tool fluency**: models drive the warm `vernac` daemon effectively
   (incremental compile, scenario runs, error iteration).
3. **Safe operations**: models treat Flyway migrations, backfills and event
   delivery with the care the contracts demand.
4. **DDD quality**: ubiquitous language, real invariants, useful scenarios.

## Layout

```
tasks/       one folder per task: task.json (prompt, spec, difficulty, checks)
solutions/   golden solutions, one folder per task, verified against the daemon
traces/      SFT traces (JSONL): prompt -> steps -> daemon interactions -> result
checks/      how a solution is verified (daemon as the only oracle)
harness/     eval harness helpers (metrics: compile rate, scenario pass rate, pass@k)
schema/      JSON Schema for task.json and the trace format
docs/        authoring guide, anonymization review, trace format, metrics
```

## The one rule

**A task only counts if its golden solution is green against the Vernac 1.0.0
daemon** (`mvn clean test` in a wizard-generated project, compiler plus
scenario run). No solution is accepted on "looks right".

## Data hygiene (non-negotiable)

All tasks are invented. They must contain **no** personal data, credentials,
usernames, real IDs, internal project names, private URLs or paths. See
[docs/anonymization-review.md](docs/anonymization-review.md); a completed review
checklist is part of every task and every release.

## Splits

Task folders carry an explicit `split` field (`train` / `dev` / `test`).
Splits are honest: no task appears in more than one split, and near-duplicate
tasks are assigned to the same split. Metrics on `dev`/`test` drive decisions;
`train` is for SFT.

## Status

Starter package: schema + 8 example tasks. Golden solutions are written
against the 1.0.0 tutorial ground truth but are **not yet daemon-verified**
(no daemon in the authoring environment); each solution carries
`daemon_verified: false` until the CI gate (or a maintainer run) confirms it.
