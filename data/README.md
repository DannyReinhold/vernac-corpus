# Worker training data

All training data for the LoRA fine-tuning track lives under `data/train/`.

## Batch 1 (current): daemon-verified

Batch 1 was regenerated on 2026-12-06 against a **real Vernac 1.0.0 CLI** and
replaces the earlier synthetic draft completely:

- **120 short exercises**
  - 49 syntax exercises (value objects, enum lifecycles, repository queries,
    recorded events, ports/adapters, REST errors): every module + scenario
    suite was compiled and executed by the real 1.0.0 ScenarioCli; all
    scenarios PASSED. The captured CLI outputs are embedded per record
    (`real_verification`), `verified: true`, `execution: "daemon_verified"`.
  - 27 jdbc, 28 tools, 16 ddd decision/review drills without an executable
    model target (`execution: "not_applicable"`, marked honestly).
- **30 full worker runs** with **real tool outputs** (never fabricated):
  - 12 direct runs, 9 correction runs (9 unique real diagnostics from 9
    deliberately broken workspaces), 2 escalation runs (2 real CLI symbol
    describes), 7 persistence-upgrade runs (model part executed against the
    CLI; the Flyway review part is a rule-based review, stated as such -
    the daemon has no Flyway tool).

- **Multi-read turn discipline** (added 2026-12-06, mirroring the current
  Axiomant worker guidance): every one of the 30 worker runs batches its
  independent read operations - two `describe_symbol` calls with the real
  captured CLI describe outputs - into a **single turn** instead of
  serializing them one per turn. The tools drills include a `batched-reads`
  case teaching exactly this. This trains the worker to collect the context
  it needs per turn in parallel tool calls.
- `manifest.json` records composition, provenance and the honesty-gate result.

## Format

### Short exercises (`exercises-*.jsonl`, split parts `-p1..-pN`)

One JSON object per line:

- `id`, `kind: "exercise"`, `split`, `language: "en"`, `vernac_version: "1.0.0"`
- `focus`: `syntax` | `jdbc` | `tools` | `ddd`; `family`, `difficulty`
- `context`: Axiomant-style worker context (system prompt, project rules,
  structured English ticket)
- `expected`: reference answer (full verified module + scenarios for syntax
  exercises) - **never part of the worker context**
- `real_verification` (syntax): captured check/test JSON of the real CLI run

### Full worker runs (`worker-runs-*.jsonl`)

One JSON object per line, an Axiomant worker session:

- `run_id`, `focus`, `run_type`: `direct` | `correction` | `escalation`
- `persistence_upgrade`: true when the ticket includes an upgrade with
  existing data
- `steps[]`: `assistant` and `tool_call` steps carry `train_target: true`;
  `tool_result` steps carry `train_target: false` and are **input data only**
- `acceptance.executed_scenarios` > 0 always (a run with zero executed
  scenarios never counts as success)
- `execution: "daemon_verified"` + `provenance` on every run

## Honesty rules

Every `tool_result` in the worker runs is an unmodified output of the real
Vernac 1.0.0 ScenarioCli captured 2026-12-06 (check/test runs, broken-workspace
diagnostics, symbol describes), or an explicitly marked human-side escalation
response. Decision drills without an executable target are marked
`not_applicable` instead of being passed off as verified. Nothing was
fabricated.
