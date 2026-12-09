# End-to-end transfer follow-up to 4B v4

The generation and checks target observed fault families on independently
authored workspaces. They do not use frozen evaluation prompts, reference
answers, or workspaces as inputs.

- **Entity collections:** the generated use case calls an explicitly bound
  repository with the aggregate ID and addresses a specific entity with its
  own ID. Separate contracts cover read-only lookup, removal with a typed
  result, and capacity-limited booking with a typed result. Java checks
  exercise two identities, exact return values, unrelated entities, missing
  IDs, and no save or state change on rejection.
- **Recorded events:** use cases advance saved state and emit on different
  schedules. Probes inspect post-update counts, exact stored payloads,
  emission cardinality, and the synchronous listener's downstream effect.
- **REST:** local loopback probes call the generated adapter through the
  use case, compare different payloads for the same status, and check
  default handling, absent responses, domain rejections and integration
  categories. Cases include nested predicates and rate-limit thresholds.
- **Authorization:** generated use cases run under an explicit resource
  and controlled grants. The checks cover NO/ALL/ANY grants, the wrong
  resource and repository side effects for allowed and denied invocations.

Every new first draft passes ScenarioCli check/test and independently
executes generated Java. Twenty-four deliberately damaged workspaces
receive a minimal repair target and a diagnostic-feedback dialogue. Four
additional cases retain a correct model and change only a misleading
scenario expectation.
Case pairs with real model-check rejection also yield a blind verdict
and a grounded verdict, with equal valid/invalid counts. Blind targets
do not assert observations from tools they did not receive.

Replay with the existing Vernac 1.0.0 JVM dependencies:

```sh
python data/evidence/transfer-v5/build_pack.py --java "$VERNAC_JAVA" --classpath "$VERNAC_TEST_CLASSPATH"
python data/evidence/transfer-v5/scenario_repairs.py --java "$VERNAC_JAVA" --classpath "$VERNAC_TEST_CLASSPATH"
```

Compare cold first-attempt implementation scores per family. Report blind
and evidence-assisted verdicts independently. Keep recovered tickets and
repair-attempt counts separate, and check existing invariant, repository,
basic value, and enum coverage for regressions. Runtime checks in this
pack establish correctness of the training answers. They do not add
claims of runtime coverage to the frozen acceptance scores.
