# Contributing

1. **Invent, don't copy.** Tasks and solutions must be newly invented and
   production-near. No real-world identifiers, secrets, or internal project
   material. Complete the checklist in
   [docs/anonymization-review.md](docs/anonymization-review.md) and record it
   in `task.json`.
2. **Schema first.** `tasks/<id>/task.json` must validate against
   `schema/task.schema.json`. Run `python3 harness/validate.py`.
3. **Daemon gate.** A task only counts when its golden solution is green
   against the Vernac 1.0.0 daemon (`./mvnw clean test` in a wizard project,
   all `checks.scenario_ids` present in the report). Until then set
   `daemon_verified: false` and mark the task as draft in your PR.
4. **Honest splits.** Assign `split` on creation; keep sibling tasks in the
   same split; never move a task between splits after metrics were reported
   on it without noting the change.
5. **Traces.** Follow `schema/trace.schema.json`; strip environment details;
   red traces must be marked `daemon_red`.
6. **Licensing.** Code and data are Apache 2.0. Borrowed text from the Vernac
   project keeps its attribution in NOTICE.
