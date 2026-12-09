# Gen 6 cold-run follow-up

The raw acceptance results identified repeated boolean-operator spelling
errors, an incomplete query modifier, Java statements inside a native
adapter body, a false-valid verdict on an immutable field, and a positive
scenario that violated its own model's limit. The replay applies these
fault families to existing, independent training workspaces. It reads no
acceptance-ticket solutions or captures.

The warm probe added two independent examples of an explicit aggregate
`id` colliding with Vernac's generated identity. The corrected answers
preserve the bracket-declared identity and all lifecycle or event scenarios.

Each repair has a saved candidate and a one-file answer. Three candidates
pass the model check but fail one scenario because the test input violates
the task's limit. Only the scenario file is repaired. The other eleven
candidates carry actual compiler diagnostics. The training assembly also
renders all fourteen as feedback conversations. Only the final patch is a
training target. The eleven compiler failures each have a matched green
workspace, with blind and evidence-assisted verdict targets.

The adapter and service fixtures were rechecked against generated Java.
The adapter replay exercises offsets that lie exactly at the exclusive
lower bound and just above it, through the configured adapter and use case.
The optional query fixtures already have generated PostgreSQL checks for
both a supplied ceiling and an absent ceiling in the
[Gen 6 runtime transcript](../gen6/runtime-results.txt). Those fixtures were
replayed here with ScenarioCli after restoring the guard. The PostgreSQL
checks were recorded in Gen 6.

Replay the source faults with:

```sh
python data/evidence/cold-recovery/generate.py --java "$VERNAC_JAVA" --classpath "$VERNAC_TEST_CLASSPATH"
```

The existing generated-code replay supports `--family port` and
`--family service`. Its JDBC environment variable is only used to open a
database connection for database-backed families. The extra runtime checks
apply to the training fixtures. The 50 frozen acceptance tickets and their
grading protocol remain independent.
