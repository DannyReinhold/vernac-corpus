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


## Language-coverage pack (seed2, 2026-12-06)

## Corpus review 2 (2026-12-06): task-kind reclassification + export gate v2

A second review (against commit ef1eef0) found that all 27 exported worker
runs were change tickets whose solutions had been pre-staged: no in-session
edit was recorded, yet the final train-target responses claimed a patch
hand-over (example: wr-tr-0001). Every run was audited individually:

- **16 verification runs** (former direct runs incl. the language-coverage
  pack): ticket, responses and real outputs now consistently describe
  verifying an already-present saved implementation (describes, check,
  scenarios). No patch claims.
- **9 diagnosis runs** (former correction runs): the real ERROR diagnostics
  are the training content; the runs state the root cause and confirm the
  saved state no longer reproduces the failure. The earlier "applying the
  minimal fix" claim (an unrecorded edit) is gone; the repair evidence
  lives in ref-fix-001, which IS a recorded change trace.
- **2 escalation runs**: the human-side clarification is marked as such;
  the finals no longer claim implementation.
- **7 persistence runs stay excluded** (unverified change, no replay).
- The full-change traces in the export are now exactly the three reference
  runs. ref-mig-001 was additionally re-verified with **real Flyway OSS
  10.22.0** (V1 migrate+validate, seed rows inserted separately, 1000
  rejected pre-upgrade, V2 migrate+validate, flyway_schema_history checked,
  old rows preserved, 1000 accepted, 1001 rejected):
  `data/reference/runs/ref-mig-001/db/flyway-transcript.txt`, replay:
  `data/reference/runs/ref-mig-001/db/replay-flyway.sh`.
- **Export gate v2** (`harness/export_sft.py`) is task-kind aware: change
  tickets require a recorded in-session edit (apply_edits/apply_checked),
  the resulting patch and a before/after acceptance; a replay block,
  solution_ref and a positive scenario count alone no longer suffice.
  Full-Flyway tickets require flyway_verified evidence.
  `harness/test_export_gate.py` is the regression test: it proves the
  pre-review wr-tr-0001 (fixture `harness/fixtures/legacy-wr-tr-0001.json`,
  verbatim from ef1eef0) is rejected as a change ticket without an
  in-session edit.

Export result: 30 records (16 verification, 9 diagnosis, 2 escalation,
3 change reference runs), 7 blocked.


Batch 1 covered the core modeling vocabulary but left several Vernac language
features untrained (entities inside aggregates, services, listeners,
permissions, roles, terms). The seed2 pack closes the domain-profile gaps:

- **4 new seed tasks** (`T09..T12`): invoice lines (entity + `mut` collection
  inside an aggregate, service, `Result.of` usecase), bill of materials
  (service computation over the collection API), parcel scanning (recorded
  event, `self.emit` in the usecase, synchronous + deferred listeners), and
  permit export (permission type, role, `requires all`, ubiquitous term).
  All 4 compile and every listed scenario PASSED against the real 1.0.0 CLI
  (captures: `data/evidence/seed2/`).
- **4 new worker runs** (`wr-tr-0031..0034`, `worker-runs-language-p*.jsonl`),
  each a complete real MCP warm session: batched `describe_symbol` x2 reads,
  `check_shared_saved`, every scenario `PASSED`. Full session transcripts in
  `data/evidence/seed2/`. SFT-approved; the ledger is now **27 runs + 3
  reference runs**.
- Language features still not covered by executable data (documented, not
  hidden): views/mvc and postgres profiles, suite test configurations
  (`using` fixtures), and `expect emitted` event assertions inside scenarios
  (they require a suite test configuration outside the domain profile -
  verified by the real compiler: the syntax parses, the model check rejects
  observing events without a suite test configuration).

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
- `context`: Axiomant context aligned to the REAL contextkit texts
  (rsas/axiomant, contextkit.vernac): `system` = roleDefaultPrompt + Mission
  of the matching role (CODER; ARCHITECT for ddd exercises) + the full
  vernacSection() tech-stack text incl. daemon guidance; `project_rules` =
  pinned project rules; `ticket` = structured Axiomant ticket section
  (Ticket/Revision/Criteria/Binding rules/Known exceptions/Sources)
- `expected`: reference answer (full verified module + scenarios for syntax
  exercises) - **never part of the worker context**
- `real_verification` (syntax): captured check/test JSON of the real CLI run

### Full worker runs (`worker-runs-*.jsonl`)

One JSON object per line, an Axiomant worker session:

- `run_id`, `focus`, `run_type`: `direct` | `correction` | `escalation`
  (records additionally carry `task_kind`: `verification` | `diagnosis` |
  `escalation` | `change`, mirroring run_type; the export gate never needs
  ticket-verb inference)
- `context.tool_schemas`: "Tool grants of your role" rendering with the real
  tool names used in the run (schemas are attached as native tool definitions
  in production; the SFT rendering lists the granted names)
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

## Eval-protocol drills (2026-12-07)

The acceptance-eval baseline (FULL 3/51 PASS, BARE 2/51 PASS with
`openrouter:qwen/qwen4-35b-a3b`) showed that the base model knows multi-turn
agent workflows but not the ONE-SHOT JSON protocol of the frozen acceptance
tickets, and that it is over-sceptical on verification tickets. Two new
drill packs close exactly these gaps:

- **`exercises-eval-protocol-p1/p2.jsonl` (49 records)**: the daemon-verified
  syntax exercises re-phrased as one-shot acceptance-eval tasks. The single
  user message reproduces the exact FULL eval context of the Axiomant harness
  (role contract, vernac reference, syntax reference, `# Task` section, eval
  ticket text with namespace, exact file paths and required scenario ids);
  the trained answer is the single JSON object `{"files": {...}}` containing
  the verified module and scenario suite. No new vernac content was authored;
  each record inherits `real_verification` from its source exercise and names
  it in `derived_from`.
- **`exercises-verdict-p1.jsonl` (13 records)**: one-shot verification
  (verdict) drills. Valid cases present a workspace whose check passes and
  whose scenarios all pass (trained answer `{"verdict": "valid"}`); invalid
  cases present a workspace with one injected defect (trained answer
  `{"verdict": "invalid", "root_cause": "..."}` grounded in the real captured
  daemon diagnostic). All 13 workspaces were live-verified with the real
  Vernac 1.0.0 daemon on 2026-12-07; the defect classes mirror the real
  captured diagnostics in `data/evidence/broken/`.

Record fields: `task_kind` (`one-shot-eval-protocol` /
`one-shot-verdict-protocol`), `context.user` (the exact composed one-shot
prompt), `response.content` / `expected.answer_json` (the JSON answer),
`derived_from` (source exercise), `verified`/`execution`/`verification_note`
and `anonymization_review` as in the rest of the corpus.

## Incremental change run (2026-12-07)

`ref-inc-001` (`data/reference/ref-inc-001.jsonl`, workspace under
`data/reference/workspaces/ref-inc-001/`, full MCP session transcript under
`data/reference/runs/ref-inc-001/`) adds a fourth real reference run that
trains the **incremental warm-daemon loop** on a small ticket (raise the
AirFlow bound from 120 to 250):

1. baseline `check_shared_saved` + two batched `describe_symbol` reads,
2. in-session model edit (`apply_edits`), `check_overlay` valid,
3. **one targeted scenario run** (`test_scenario`) that really FAILED -
   the stale suite still pinned the old bound,
4. diagnosis from the scenario outcome alone, suite realigned in the next
   edit (reject case 300, new 250/251 boundary pair),
5. `check_overlay` + `test_affected_overlay` (4/4 PASSED),
6. `apply_checked` publish, working-tree persistence, shared warm
   verification of the two decisive scenarios at saved revision 1.

The mid-run failure and the recovery are real captured daemon outputs; the
gate accepts the run as a recorded change (in-session edits + before/after
acceptance). Gates green against main: validate 12 tasks / 38 worker-run
records / 182 exercise records, gate-test 12/12, export 31 + 182.


## Short worker context v1 + SFT converter (2026-12-07, manifest 2.6.0)

Training target: a worker that solves unknown tickets from project rules and
REAL tool schemas alone - no Vernac language reference in the prompt.

- All 38 worker/reference records: the embedded "Vernac quick reference" was
  removed from context.system (CODER role contract, stack and daemon usage
  guidance stay). context.context_variant=worker-short-v1.
- context.tool_schemas now carries NATIVE tool definitions
  ({"type":"function","function":{"name","parameters":<json schema>}}),
  mirrored from the Vernac 1.0.0 tool contract; the grants are exactly the
  tools used in the recorded session. A text list of tool names is no longer
  accepted as tool schema evidence.
- harness/sft_converter.py serializes the export output into chat-format
  samples: native tools field, parallel tool_calls preserved as one assistant
  message, tool_call_id <-> result mapping, loss mask trains ONLY assistant
  messages and tool calls (system, user, tool results and acceptance data
  never train). Groups: worker-multiturn, exercise-classic,
  one-shot-eval-protocol, one-shot-verdict-protocol; report.json carries the
  token share per group (chars/4 heuristic until the Qwen tokenizer is used).
- The 71 JDBC/tools/DDD decision drills carry review metadata but no trained
  assistant answer; the converter skips them explicitly instead of
  fabricating answers.
- Converter report vs 2.6.0: 142 samples, ~295k approx tokens. Shares:
  one-shot-eval-protocol 41.9%, worker-multiturn 26.4%, exercise-classic
  20.6%, one-shot-verdict-protocol 11.1%. Native multiturn runs are the
  training priority; the next change-trace batch is planned to shift the
  worker share up.
- Flyway evidence repair (review finding): ref-mig-001 transcript/replay in
  the repo were READERR placeholders; the real raw outputs (V1/V2 migrate,
  validate, flyway_schema_history, preserved legacy rows, 1000 ok, 1001
  rejected) are restored and the export gate now rejects missing or
  placeholder evidence files.

## BARE training export (2026-12-08)

The default SFT export selects 49 corrected BARE implementation drills,
13 BARE verdict drills, and 13 targeted BARE implementation/repair drills.
The 62 historical FULL one-shot records remain in the corpus with
`sft_export: false`. Use the separate BARE groups in the converter output.
The parity test reads these exported groups directly.

None of the 49 original implementation solutions uses `self intValue`.
The targeted set includes seven solutions that use it, as well as examples
that distinguish named components from unnamed ones, enum declarations
and qualified enum references, cross-field bounds, and repair of existing
source. The ten newest solutions passed 30 named scenarios under the
Vernac 1.0.0 ScenarioCli domain profile. The two repair starts also
produced real compiler diagnostics before applying their golden files.
The acceptance tickets and reference solutions are outside this batch.

## Model discovery in warm workspaces

The three `ref-discovery-*` change traces start in invented workspaces with
an existing validation rule and boundary tests. They capture a symbol search,
incoming relationship lookup, targeted red test with the old model, model
edit, green affected scenarios, and saved-state verification in one warm
Vernac 1.0.0 MCP session. The assistant portions are authored demonstrations.
The request and result payloads are captured from real ScenarioCli sessions.

Each workspace contains its original files under `start/` and its final
files under `src/`. For a replay, run the session against a disposable copy
of `start/`. After the response to `apply_checked`, write the supplied final
files to the disposable workspace before resuming the saved-state checks,
as the recording driver did. These are Vernac tool traces with a synthetic
worker context. They carry no Axiomant harness completion call.

## Advanced workflow exercises

The `workflow-implementation` SFT group contains three file-producing
tickets with executable evidence. The schema fixture generates initial and
incremental candidates and snapshots, runs schema-check against disposable
PostgreSQL, and replays a Flyway upgrade with a seeded old row. The inbound
HTTP fixture compiles generated Java and checks 204, 400, and 422 outcomes
through MockMvc. The module fixture verifies separate compiler descriptors,
external type reuse, and generated provider binding. It does not boot the
provider in a runtime application.

The separately selectable `workflow-plan` SFT group contains nine
reference answers covering schema history, backfill, HTTP/MVC tests, module
activation and migration ownership, and the Axiomant completion boundary.
These are planning exercises. The existing daemon probe shows why the
Axiomant completion tool cannot be executed through Vernac MCP.

## Scenario-c follow-up

The raw replay on December 8 captured 37 FT-SHORT answers with valid JSON
protocol and namespaces in both files, yet zero compilable implementations.
The first errors repeatedly involved invented brace declarations, enum
keywords, or aggregate identities and bodies. The captured BASE-FULL
subset also shows native behavior and optional repository-filter errors.
The reruns are partial (FT-SHORT 37, BASE-FULL 23, FT-FULL 0), so they
are diagnostic evidence and not a replacement for the original scores.

Four new BARE examples cover mutable aggregate state and native behavior,
qualified enum values, optional query parameters (`when present`), and
absent stored fields (`is absent`). They use new domains. Nine named
scenarios passed Vernac 1.0.0 ScenarioCli. The repository declarations
compile in the domain profile; the scenarios exercise domain behavior,
not PostgreSQL query execution.

## Native Axiomant completion targets

Pass `--submit-verdict-tool /path/to/axiomant-function.json` to
`harness/sft_converter.py` with the actual native function definition from
Axiomant's tool grants. The converter validates the authored terminal
arguments against that schema and emits three variants in the separate
`worker-harness-completion` group. A variant ends with a native assistant
tool call and contains no simulated tool response. Train a variant in
place of its matching discovery sample if using the completion group.
The completion call itself has not been executed in Axiomant. The normal
export remains available without the role-specific tool definition.
