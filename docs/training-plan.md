# Worker training plan (evaluated proposal, adapted)

Source: external proposal (ChatGPT) for the LoRA fine-tuning of Qwen4-35B-A3B as
an Axiomant worker for Vernac 1.0.0, evaluated on 2026-12-06 and adapted to the
corpus methodology of this repository.

## Evaluation summary

Adopted (strong points of the proposal):

- **Two example kinds**: short exercises (drills) + full worker runs
  (end-to-end sessions with tool calls). Matches the existing
  tasks/solutions/traces split and the SFT-trace methodology.
- **Focus areas** map cleanly to the corpus categories: native syntax,
  JDBC/schema/Flyway, tool use with the warm daemon, DDD decisions.
- **Run-type mix** (direct / correction loop / justified escalation) is exactly
  the behavior Axiomant wants to teach: daemon fluency, honest recovery steps,
  and precise escalation on genuinely open decisions instead of silence.
- **Train targets vs input data**: worker messages and tool calls are trained,
  tool responses are inputs. Reference solutions and hidden checks stay out of
  the worker context.
- **Held-out discipline**: validation cases and hidden test tickets, whole
  task families withheld before variant generation, plus test tickets in
  projects that never appear in training or validation.
- **Scenario discipline**: a run with zero executed scenarios never counts as
  success. Matches `docs/trace-format.md`.

Adjusted (deviations from the proposal, with reasons):

1. **Language**: all tickets, project rules, worker messages and acceptance
   texts are English, and the context is Axiomant-shaped (system prompt with
   role, binding project rules, tool schemas, structured ticket). Rationale:
   Axiomant presents tasks to models exclusively in English with a clearly
   structured context (also a plan-package rule for agent-to-agent hand-off).
2. **Batching**: the full plan (500 train + 60 validation + 80 hidden test) is
   generated in batches. Batch 1 (this commit) contains the proposal's own
   starting batch: 120 short exercises + 30 full worker runs. The generator
   (`harness/generate_dataset.py`) scales to the full plan by configuration.
3. **Honesty gate: passed for batch 1**. The proposal demands "do not invent
   tool outputs". Batch 1 was regenerated on 2026-12-06 against a real Vernac
   1.0.0 CLI (ScenarioCli check/test on the build host): 8/8 seed solutions and
   49/49 syntax exercise workspaces compile and pass all scenarios; the 30
   worker runs embed only captured CLI outputs (including 9 unique real
   diagnostics from deliberately broken workspaces and 2 real symbol
   describes). All records carry `execution: "daemon_verified"`
   (`"not_applicable"` for decision drills without an executable target).
5. **Multi-read turns**: worker runs batch independent read operations
   (e.g. two `describe_symbol` calls) into a single turn as parallel tool
   calls, matching the current Axiomant worker guidance that workers request
   multiple read operations per turn instead of serializing them.
4. **Anti-pattern drills**: the recovery exercises encode the known
   anti-pattern list (Java-style predicates where native Vernac is required,
   `order by` without a list query, `!=` against nullable fields, long literals
   without `L` suffix, raw types in port signatures, missing RLS on event
   tables).

## Full target distribution (from the proposal, binding for later batches)

| Focus | Short | Full runs |
|---|---|---|
| Vernac syntax & native modeling | 155 | 30 |
| JDBC, schema & Flyway | 85 | 35 |
| Tool choice, warm daemon, incremental work | 90 | 40 |
| DDD modeling decisions | 50 | 15 |

Full runs: ~75 direct, ~35 correction loops, ~10 justified escalations; at
least 20 persistence tickets require an upgrade with existing data.

Validation: 60 cases (36 short, 24 full). Hidden test: 80 tickets
(24 syntax, 20 persistence, 24 tool use, 12 DDD), whole families withheld
before variant generation, and 40 test tickets in at least two projects that
appear nowhere in training or validation.

## Provenance and verification per run

Each full run records: reproducible starting state (`context.project` + task
reference), the ticket, the executed session with tool calls and responses,
the final patch (by reference), and the acceptance result. `author` and
`execution` fields distinguish human/model and verified/synthetic.

## Open items

- **Acceptance eval harness (2026-12-06, implemented)**: eval/ contains a frozen
  acceptance suite of 50 daemon-verified tickets (40 implementation across the
  10 trained skill families, 5 repair with broken starts, 5 verification
  valid/invalid), a SHA-256 freeze manifest (eval/tickets/FROZEN.json), freeze
  verification evidence (eval/evidence/), a mock/live runner that grades every
  answer through the real ScenarioCli, three comparison configurations
  (qwen4-base-full, qwen4-base-short, qwen4-ft-short: full context vs short
  context without language reference/examples, base vs fine-tuned), and a
  record mode (eval/record.py) that turns new warm-session tickets into
  gate-compatible training records. Ticket domains are disjoint from all
  training domains to avoid memorization artifacts.
- ~~Real daemon access for 1.0.0~~ done: batch 1 verified against the real CLI
  on the build host (ScenarioCli check + test).
- **Language-coverage pack (seed2, 2026-12-06)**: 4 new daemon-verified seed
  tasks (T09 invoice lines: entity + mut collection in an aggregate; T10 BOM:
  service computation over collections; T11 parcel events: recorded event,
  usecase emit, synchronous + deferred listeners; T12 permit export:
  permission type, role, requires all, ubiquitous term) plus 4 real MCP
  warm-session worker runs (wr-tr-0031..0034, SFT-approved). Closes the
  entity/service/listener/authorization gaps found by the language audit.
  Syntax confirmed against the real compiler includes: `entity E[Id](Field) list Es;`,
  scenario fixture construction `Given(Es(), Vo(...))`, VO factories `Vo.of(...)` in
  Java bodies, `expect (a b c == lit);` field-path comparisons,
  `role ns.Name { permission P.M; }`, and `self.emit(...)` valid in usecase
  bodies (an emit inside an aggregate behavior fails the scenario run).
  Still open below the domain profile: views/mvc/postgres profiles, suite
  test configurations (`using` fixtures), `expect emitted` assertions.
- **Corpus review 2 (2026-12-06, after ef1eef0)**: the 27 exported worker
  runs were change tickets with pre-staged solutions and unrecorded
  "repairs"; all were re-audited and reframed as honest runs over an
  existing model - 16 verification, 9 diagnosis (real ERROR diagnostics
  as training content), 2 escalation (human-side clarification marked).
  No train-target response claims an edit that is not recorded in the
  session. Full change traces now come only from the reference runs.
  Export gate v2 (harness/export_sft.py) enforces this per task kind
  (recorded apply_edits + before/after acceptance for change tickets;
  flyway_verified required for full-Flyway tickets);
  harness/test_export_gate.py is the regression test against the
  verbatim pre-review wr-tr-0001. ref-mig-001 re-verified with real
  Flyway 10.22.0 (transcript + replay script under
  data/reference/runs/ref-mig-001/db/). Future batches: generate change
  runs the ref-warm-001/ref-fix-001 way (edit in-session, before/after
  acceptance) or as explicit verification/diagnosis tickets from the start.
- Event-emission scenarios (`expect emitted`) require suite-level `using`
  fixtures (mvc/postgres profile); modeled for batch 2.
- Suite `profile mvc using` fixtures and runtime HTTP behavior are not
  exercised by the plain domain profile used in batch 1.
- Extend `schema/` with a JSON Schema for `exercise` and `worker_run` records.
- Chat-template alignment for Qwen4-35B-A3B (chat template, mask boundaries
  for train targets) - coordinate with Axiomant A117.
- **SFT ledger (2026-12-06 corpus review)**: 23/30 batch-1 runs approved, 7
  persistence-upgrade runs excluded (ticketed change never applied in-run, outputs
  verify the pre-change seed solution only). Three verified reference runs added
  (warm daemon, correction loop, Flyway upgrade incl. real PostgreSQL verification);
  `harness/export_sft.py` gates the export, `harness/validate.py` checks integrity.
  Batches 2-4 must generate persistence runs the same way as `ref-mig-001`: the
  change applied in-session with before/after acceptance evidence.
- Batches 2-4: remaining 260 short exercises, remaining 90 full runs (needs
  new seed tasks with authorized, anonymized domains - batch 1 covers all 8
  existing seed workspaces), 60 validation cases, 80 hidden test tickets with
  family hold-out and two unseen projects.

## Native expression coverage

The native-expression drills exercise arithmetic where it has a domain
purpose. Tile counts use a remainder and grouped conjunction, calibrated gain
uses several guards with a grouped alternative, panel dimensions use a
product, and sheet planning uses grouped integer arithmetic with a
zero-divisor guard. The hopper exercise combines arithmetic guards and a
native state update, including rejection with unchanged state.

These are SHORT-context training tasks in independent namespaces. The
answer files carry ScenarioCli evidence and checksums. The existing frozen
acceptance tasks and historical training manifests are independent of this
pack.
