# Gen 6 hard-skill implementation exercises

These are first-draft BARE implementation tasks. Each of the seven families
has three structural shapes. Each shape has two workspace variants. Some
common declarations come from the Gen 4 templates; the new tasks modify the
model structure and run tests that exercise those modifications.

| Family | Structures exercised |
| --- | --- |
| Repository | Guarded optional ceiling, presence plus prefix, negated closed range |
| Event | Second recorded event and listener port, conditional emission, transient event and listener |
| Entity collection | Remove by entity ID and adjust total, clear and reset, count entities separately from quantity |
| Service | Maximum, integer average, threshold count in the generated use-case result |
| Port | Scale and offset, bounded output, second port with a native adapter |
| REST | Richer transport DTO, explicit 410 failure distinct from absent 404, DELETE use case and 403 classification |
| Authorization | Single permission, cross-permission-type conjunction, disjunction |

The Vernac checks and scenarios run on the exact answer files. The generated
Java replay binds each runtime result to its executed model hash. It uses
real PostgreSQL for repository results, a loopback server for REST, the
generated AuthorizationGuard wiring and verified tenant scopes for
authorization. The event tests use the real event runtime and generated
listeners. The per-event storage and some repository dependencies are test
doubles in these exercises. Gen 5's dispatch replay covers persisted events
against PostgreSQL.

From a clean checkout with Java 25, Vernac 1.0.0, runtime dependencies, H2
and the PostgreSQL JDBC driver, use a fresh disposable PostgreSQL database:

```sh
python data/evidence/gen6/generate.py --classpath "$VERNAC_TEST_CLASSPATH"
python data/evidence/gen6/replay_runtime.py > data/evidence/gen6/runtime-results.txt
python data/evidence/gen6/stamp_runtime.py
python harness/validate.py
```

Set VERNAC_TEST_JDBC_URL, VERNAC_TEST_DB_USER and VERNAC_TEST_DB_PASSWORD for
the disposable database; the replay creates and uses the exercise schemas.
The normal explicit mix assembles these records into the BARE implementation
group. The frozen acceptance tickets are independent of these workspaces.
A passing fixture replay verifies the target. Model success is measured by
the separate first-attempt and recovery acceptance scores.

## Preparation and acceptance

Use the [preparation and acceptance commands](../../../docs/round5.md) from
this checkout with a fresh preparation directory. The explicit assembler
requires all 42 Gen 6 implementations to survive the export gate and keeps
the retrieved Gen 5 recovery and warm-worker data. The verified Qwen mix is
608 train and 58 dev. See [the split IDs](mix.json) and
[the token counts and hashes](tokenization.json). The Gen 5 checkpoint and
ongoing acceptance are independent of this change.
