# Harness

Opinionated-but-thin helpers around the daemon oracle.

- `verify_solution.sh <taskId>`: materializes a wizard project, copies the
  golden solution, runs `./mvnw clean test`, exits 0 iff green.
- `validate.py`: validates every `tasks/*/task.json` against the schema and
  checks for duplicate ids and split leakage (same-requirement tasks across
  splits).

## Planned (in the model-side harness, not this repo)

- Warm daemon pool: N pre-started wizard projects to avoid cold-start noise.
- Batch runner: for each task, k generations, one generation per project,
  records compile/scenario outcomes into a results JSONL compatible with
  `schema/trace.schema.json`.
- Metric report: the four rates plus per-band breakdown.

Run scripts with bash; they expect `mvn`, JDK 25 and the 1.0.0 artifacts from
Maven Central.
