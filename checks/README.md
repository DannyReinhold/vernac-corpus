# How solutions are verified

For every task `tasks/<id>/task.json`:

1. Create a fresh Vernac wizard project (JDK 25, Vernac 1.0.0 artifacts).
2. Copy `solutions/<id>/main/**` into `src/main/vernac/` and
   `solutions/<id>/test/**` into `src/test/vernac/`, preserving namespaces.
3. `./mvnw clean test` must be green (compiler + generated JUnit bridge).
4. Every ID in `checks.scenario_ids` must appear in the surefire report.
5. Forbidden textual patterns must not occur in the solution.

Until a solution passes this gate, `daemon_verified` in `task.json` stays
`false`. CI runs schema validation, duplicate checks and this gate for every
task marked `daemon_verified: true`; drafts are listed but excluded from
metric runs.
