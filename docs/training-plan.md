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
3. **Honesty gate first**: the proposal demands "do not invent tool outputs".
   In the authoring sandbox no Vernac 1.0.0 daemon is reachable, so every
   batch-1 run is marked `execution: "synthetic_unverified"` and each
   `tool_result` is an explicitly labeled synthetic expected observation.
   Nothing enters actual SFT training before the daemon gate passes (real
   compile + scenario runs against 1.0.0, warm pool). The next milestone is
   therefore: run the batch-1 runs (and the 8 seed solutions) against a real
   daemon, replace synthetic observations with real ones, flip `verified` /
   `daemon_verified`.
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

- Real daemon access for 1.0.0 (candidate: prod02 warm daemon via the Vernac
  bridge, or RunPod worker) - blocks flipping `verified` flags.
- Extend `schema/` with a JSON Schema for `exercise` and `worker_run` records
  (currently documented in `data/README.md`).
- Chat-template alignment for Qwen4-35B-A3B (chat template, mask boundaries
  for train targets) - coordinate with Axiomant A117.
- Batches 2-4: remaining 260 short exercises, remaining 90 full runs,
  validation cases, hidden test tickets with family hold-out.
