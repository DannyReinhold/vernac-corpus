# SHORT implementation pack

These 30 complete implementation tasks use separate training namespaces.
Each family has six examples. The task text specifies the contract and the
learner produces the model and its scenario file in the frozen harness's
SHORT answer format.

| Family | Variants | Independent generated-code checks |
|---|---|---|
| Entity collections | Cardinality limits and removal, quantity budgets and clearing, duplicate codes and entity counts | Boundary acceptance, rejection code, unchanged collection and quantity on rejection, shape-specific state update |
| Services | Weighted sums, per-item handling fees, weighted excess and threshold filtering | Empty and mixed batches, score through the use case, repository read without save |
| Events | Recorded threshold and parity triggers, transient notification on every registration | Saved state, exact count and aggregate-ID payloads, synchronous listener delivery and recorded payloads |
| Permissions and roles | Single permission, ALL and ANY, read-only and mutating use cases | Grants and resource IDs, partial ALL and empty grant denial, no repository side effects when denied |
| REST errors | Flat and nested payload predicates, local authentication and remote failures, 404 as absence | Generated HTTP adapter over loopback, bound request path, response mapping, absence, typed rejection, default handling and integration category |

The replay runs ScenarioCli 1.0.0 on the exact answer files. It separately
compiles the generated Java and exercises the public aggregate/use-case
interfaces from Java. The runtime transcript binds each set of assertions
to the SHA-256 of its model. The export gate requires this evidence. Role
declarations are checked by Vernac, and runtime access checks inject
controlled grants and resources to exercise the generated use-case guards.
Recorded-event tests use an in-memory capture of the event storage port
inside a transaction, and REST tests use a local HTTP server.

Replay with a JDK 25 executable and the same Vernac/JVM dependencies as the
existing Gen 6 runtime replays:

```sh
python data/evidence/implementation/replay.py --java "$VERNAC_JAVA" --classpath "$VERNAC_TEST_CLASSPATH"
```

With `--family`, the command runs a single family without publishing a
partial dataset. Neither the frozen acceptance tickets nor their captured
answers are input to this pack.
