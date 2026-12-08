# Compositional Vernac training

The workspaces use the short production-shaped system message and an
independent invented namespace. The seven template families cover collection
mutation and service computation, repository filters and publication,
recorded events, configured ports, outbound REST error mapping, authorization,
and aggregate invariants with lifecycle transitions. Vocabulary and numeric
fixtures vary. Some variants also vary semantics, such as a range boundary,
authorization quantifier, deferred handler, REST classification or list clause.

For each workspace, the generator runs Vernac 1.0.0 model checks and named
scenarios. SHA-256 digests bind the evidence to the exact full model and suite.
A one-file repair includes the broken workspace in its input.
Applying only the answer file must reproduce the verified full workspace.
Paired verification drills share workspace structure and differ by an
executed fault. Their labels come from the actual outcome.

Reproduce with Java 25 and the same Vernac, Spring and test dependencies used
for the behavior-contracts replays.

```sh
python3 data/evidence/gen4/build.py --classpath "$VERNAC_TEST_CLASSPATH"
python3 data/evidence/gen4/replay_semantic.py --classpath "$VERNAC_TEST_CLASSPATH"
python3 data/evidence/gen4/replay_runtime.py > data/evidence/gen4/runtime-results.txt
python3 data/evidence/gen4/replay_runtime.py --attach data/evidence/gen4/runtime-results.txt
python3 data/evidence/gen4/replay_warm.py
```

The generated use-case replay exercises the actual generated code with
repository test doubles, a configured real adapter and a loopback HTTP
server. Repository query execution against a database, persistent event
delivery and authorization integration are outside this added runtime replay. The recorded warm MCP
runs apply one-file changes in private overlays and retest after publishing.
Their Axiomant terminal turns are authored targets grounded in the saved
checks. See the [assembler and training recipe](../../../docs/round4-training-input.md).
