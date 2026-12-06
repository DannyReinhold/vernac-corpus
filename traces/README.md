# Traces

One JSONL file per source, e.g. `traces/train-2026-12.jsonl`. Each line
validates against `schema/trace.schema.json`. Traces capture prompt, model
steps, daemon interactions (compile errors, scenario failures, fixes) and the
final daemon outcome. Green traces (`daemon_green`) are SFT candidates; red
traces are marked and kept separately.
