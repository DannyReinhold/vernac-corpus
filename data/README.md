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

## SFT export ledger (corpus review 2026-12-06)

- **Approved for SFT: 23 of 30 worker runs** (12 direct, 9 correction, 2 escalation)
  plus **3 reference runs**. Every approved run carries a `replay` provenance block
  stating exactly what was executed, what was not, and where the raw captures live.
- **Excluded: the 7 persistence-upgrade runs** (`wr-tr-0024..0030`). Their tickets demand
  a model change, but the change was never applied in the run; the embedded outputs
  verify only the unmodified seed solution. They stay in the corpus marked
  `sft_export: false`, `execution: "unverified_change"` with a verification note -
  honest history instead of deletion. The real replacement is `ref-mig-001`.
- `harness/export_sft.py` is the export gate: it writes only approved, verified records
  and blocks unverified runs, invalid references and zero-scenario runs.
  `harness/validate.py` checks run ids, `solution_ref` existence and replay provenance.
- `final_patch.solution_ref` now points at the real repository paths
  (`solutions/T01-library-loan`, ...).

## Reference runs (`data/reference/`)

Three complete English reference workflows, executed for real on 2026-12-06 as single
warm MCP sessions (`vernac mcp`, Vernac 1.0.0, JSON-RPC over stdio):

- `ref-warm-001` - warm daemon: staged test first (scenario FAILED pre-change), model
  edit via `apply_edits`, `check_overlay`, targeted scenario PASSED, affected scenarios,
  `apply_checked` publish, shared warm verification. Ticket: cap container mass.
- `ref-fix-001` - correction loop: reproduced broken workspace, real compiler
  diagnostics ("Unknown mutable field 'status'"), minimal repair via `apply_edits`,
  check + affected scenarios green, publish, shared warm verification.
- `ref-mig-001` - Flyway upgrade (the honest replacement for the ticket of
  `wr-tr-0024`): Quantity bound 500 -> 1000, boundary scenario FAILED pre-change /
  PASSED post-change, plus a real disposable PostgreSQL 16 database: V1 applied, rows
  seeded, quantity 1000 rejected pre-upgrade, V2 constraint swap, old rows preserved,
  1000 accepted, 1001 rejected. Session and database transcripts included.

Each reference run ships its real session transcript (`data/reference/runs/<id>/`),
the reproducible workspace states and, for the upgrade, the versioned migrations.

## Evidence (`data/evidence/`)

Raw captures behind the worker runs: `describes.json` (18 real describes),
`seed/` (check+test JSON per seed task), `broken/` (9 unique real diagnostics).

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
