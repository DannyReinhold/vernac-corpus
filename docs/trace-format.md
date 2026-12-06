# Trace format and eval metrics

## SFT trace format

One JSON object per line in `traces/*.jsonl`, validating against
`schema/trace.schema.json`. A trace is an honest interaction history:
prompt, model steps, daemon calls with outcomes, fixes, final result.
Traces that ended red may be kept (marked `daemon_red`) for reward-style or
DPO use, but never enter SFT data accidentally.

Chat-template alignment is intentionally out of scope here; it is coordinated
with the model-side harness (per-model chat templates).

## Metrics

Report per model and per difficulty band:

- **compile rate**: fraction of generations the 1.0.0 compiler accepts.
- **scenario pass rate**: fraction of tasks whose required scenario IDs pass.
- **pass@k**: k independent generations per task, task counts as pass if any
  generation is daemon green. Report k = 1 and k = 5.
- **recovery steps**: average number of daemon-error iterations needed to
  reach green (lower is better; measures daemon fluency).
- **forbidden-pattern rate**: fraction of generations containing an anti-pattern.

Runs are deterministic: fixed seeds, temperature 0 for eval, one daemon per
task, cold-start amortized by a warm pool.

## Verification gate

`checks/` defines how each task is verified. The only oracle is the daemon:
compiler diagnostics and scenario runs. Textual checks (forbidden patterns)
are a fast pre-filter, never a substitute.
