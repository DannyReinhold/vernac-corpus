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

## How to train (short guide)

1. Prepare the corpus: `python harness/validate.py`, then
   `python harness/export_sft.py` (the export gate: only daemon-verified,
   replay-backed records pass; unverified runs are blocked).
2. Convert to chat samples: `python harness/sft_converter.py` (native tool
   definitions, parallel tool calls, loss on assistant tokens only; includes
   the BARE short-context groups that match the eval prompt exactly).
3. Copy the training stack from [training/](training/) to your GPU machine
   and read [docs/runpod-h200-setup.md](docs/runpod-h200-setup.md) first -
   it documents every pitfall we hit on RunPod H200 (model loading, Triton
   kernels, /dev/shm sizing, HF rate limits) and the working setup.
4. Run `training/pipeline4.sh` (gates + pretokenize), then
   `training/train_launch.sh` (cost-capped launcher -> `train_lora.py`).
   LoRA hyperparameters that worked: r=16, alpha=32, lr=1e-4, BF16, 2 epochs,
   microbatch 1, grad-accum 4, seq 8192, best checkpoint by dev eval_loss.
5. The adapter lands in `run/final_adapter`. Keep per-generation backups.

## How to run the acceptance eval

1. Serve base + adapter with `training/serve_eval.py` (vLLM, OpenAI-compatible;
   token via `VCF_API_KEY` env).
2. Point a model config at your endpoint (template:
   `eval/model-configs/`); the config also holds the daemon check/test
   commands (docker + the real Vernac 1.0.0 ScenarioCli).
3. Run the harness:
   ```
   python eval/runner.py --eval-dir eval \
       --config my-config.json --out results.jsonl [--only ev-acc-001 ...]
   ```
   The runner asks the model one-shot per ticket, writes the answer into a
   throwaway workspace, grades with the real daemon (check + scenario test),
   and captures the raw answer plus full daemon outputs per ticket
   (`raw/<config>/`). Compare runs with `eval/report.py --results a b`.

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
valid workspaces, and multi-construct repair tickets. The corpus method
works - where daemon-verified drill packs exist, passes follow; where they
are missing, they do not. The Gen-5 drill plan lives in
[data/evidence/scenario-c4-2026-12-08/raw-analysis-ft4.md](data/evidence/scenario-c4-2026-12-08/raw-analysis-ft4.md).

## Status

Active single-maintainer research project. The corpus is complete through
manifest 2.35.0 (645 exercises, 42 reference runs, ~190 daemon-verified
drill families); generations ft1..ft4 have been trained and graded; the
next step is the Gen-5 drill plan above. Expect the repository to evolve.
