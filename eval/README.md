# Acceptance Eval Harness

Frozen acceptance suite for the Vernac 1.0.0 LoRA fine-tuning track
(Qwen4-35B-A3B "Axiomant Small Workers"). 50 tickets check exactly the
skills that are trained in the corpus. The suite is reusable: ticket ids,
contents and reference solutions are frozen (SHA-256 manifest in
tickets/FROZEN.json); every run grades against the real Vernac daemon, so
results are comparable across time and models.

## Ticket inventory (50, frozen)

- 40 implementation tickets: 10 skill families x 4 variants
  - vo-bounds, enum-lifecycle, aggregate-invariant, repository-queries,
    recorded-events, entity-collections, service-computation, port-adapter,
    rest-errors, permissions-roles
- 5 repair tickets (ev-acc-041..045): broken start workspaces
  (missing mut, scenario without expect, unknown component, undeclared
  enum value, require without else)
- 5 verification tickets (ev-acc-046..050): decide valid/invalid
  (3 valid, 2 invalid starts)

All reference solutions and all broken starts were verified against the
real ScenarioCli (check + test) at freeze time; see
tickets/FROZEN.json and evidence/freeze-verify.jsonl.

Domains are invented and deliberately disjoint from the training domains,
so tickets test the trained skills without letting a model memorize
training content.

## Layout

- tickets/ev-acc-NNN.json - one ticket per file (schema:
  schema/eval-ticket.schema.json); ticket JSON embeds the worker-style
  prompt, start files (repair/verification) and expected outcome
- tickets/references/<id>/ - frozen reference solutions (implementation
  and repair)
- tickets/starts/<id>/ - frozen broken/valid start workspaces
- tickets/FROZEN.json - SHA-256 manifest, freeze date, verification method
- contexts/short.md - system prompt without language reference or examples
- contexts/full.md - system prompt with the Vernac quick reference, a
  complete model example and a construct overview
- model-configs/*.json - endpoint + daemon wiring per configuration;
  host paths go through the VC_HOME environment variable and API keys
  are never committed (see below)
- runner.py - runs tickets against a model (or --mock) and grades via
  daemon; live requests are retried with backoff and a failed request is
  recorded as a per-ticket failure instead of aborting the run
- record.py - turns a real warm-session transcript + ticket into a
  gate-compatible training record
- report.py - comparison table across configurations

## The three comparison configurations

1. qwen4-base-full: base Qwen4-35B-A3B with the full context
   (contexts/full.md, as built today)
2. qwen4-base-short: base Qwen4 with the short context
   (contexts/short.md, no language reference, no examples)
3. qwen4-ft-short: fine-tuned model with the same short context

Answer protocol (identical in both contexts): a single JSON object,
either {"files": {path: content}} or {"verdict": "valid"|"invalid", ...}.

## Host paths and secrets

Nothing server-specific is committed:

- Host paths in the configs are written as $VC_HOME/... and resolved at
  run time. Set VC_HOME to the host work directory that contains the
  Vernac CLI libs, the extra libs and the eval work area.
- The API key is never committed. Provide it either through the
  environment variable named by api_key_env (default OPENAI_API_KEY) or
  through a key file outside the repository referenced by api_key_file.

## Running

Grading always uses the real daemon through docker, so the runner needs a
python3 with a working docker CLI. On the build host (VC_HOME set, e.g.
to the directory holding the Vernac toolchain and eval work area):

    docker run --rm -e VC_HOME -v /var/run/docker.sock:/var/run/docker.sock \
      -v /usr/bin/docker:/usr/bin/docker \
      -v "$VC_HOME":/io -w /io python:3.12-slim \
      python eval/runner.py --eval-dir /io/eval \
        --config /io/eval/model-configs/qwen4-base-full.json \
        --out /io/eval/results/base-full.jsonl

    # live run: set the endpoint in the config and the API key env var
    # smoke run (references as answers, grades through the daemon):
    ... --mock --limit 6

    # comparison table:
    python eval/report.py --results base-full.jsonl base-short.jsonl ft-short.jsonl

Grading rules (objective, no LLM judge):

- implementation/repair: materialize start files + answer files, then
  daemon check must exit 0 and daemon test must exit 0 and every expected
  scenario id must appear in the test output
- repair additionally: the frozen start workspace fails check
  (recorded once at freeze time in FROZEN.json)
- verification: the verdict must equal the frozen expected verdict

## Record mode (turn eval tickets into training data)

1. Define a ticket (own JSON following schema/eval-ticket.schema.json;
   ids outside the ev-acc-* range, e.g. ev-tr-001).
2. Drive a real warm MCP session against ScenarioCli for that ticket
   (driver pattern as in data/reference/runs/*; transcript = JSONL of the
   JSON-RPC stdio session).
3. Convert:

       python eval/record.py --ticket my-ticket.json \
         --session session-output.jsonl --run-id wr-rec-0001 \
         --transcript-path data/reference/runs/<id>/session-output.jsonl \
         --solution-ref solutions/<id>/ --out record.json

4. Place record.json in data/train/, commit the transcript and workspace
   to the repo, then run harness/validate.py and harness/export_sft.py.
   Both gates must stay green.

## Freeze policy

Tickets, references, starts and both contexts are frozen. Changes require
a new freeze manifest and a fresh verification run. Results files
(results/*.jsonl) are per-run artifacts, not frozen; do not commit live
model outputs unless reviewed as training data via record mode.
