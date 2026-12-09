# Public hard-skill learning probes

The same contract and generated-code oracle run at three information levels
for each family. Treat results as a learning diagnostic. The public fixtures
reuse established grammar patterns under distinct namespaces and constraints.
They are outside the SFT export and do not qualify a model for release.

| Family | Contract under test | Behavior-only mutant |
|---|---|---|
| Entity collection | Remove the specified contained entity via its own ID, return the actual total, and preserve the other entity and state on rejection | Leaves the target in place |
| REST | Route different bodies at the same status, and classify rate limiting at the exact threshold | Classifies the prior attempt as rate limiting |
| Service | Cap each quantity before weighting and return the computed result through the use case | Ignores the cap |

`fixtures.py` reproduces the suite. `behavior_gate.py` independently
compiles and invokes the generated code. It uses the same oracle for all
levels and alternatives. Candidate source must run inside the isolated
grading environment. Inference endpoints never need the fixtures for the
oracles or the code that runs them.

On the grader, set `VERNAC_TEST_CLASSPATH` and `VERNAC_JAVA`. Use the usual
Vernac service config and add the following command mappings. Adapt
`python3` and the script path to the grader's isolation wrapper and mount
layout. In the example the entire command runs inside the existing grading
sandbox, with `{ws}` supplied by the harness.

```json
{
  "behavior_gates": {
    "entity": "python3 eval/evidence/learning-probes/behavior_gate.py --case entity --workspace {ws}",
    "rest": "python3 eval/evidence/learning-probes/behavior_gate.py --case rest --workspace {ws}",
    "service": "python3 eval/evidence/learning-probes/behavior_gate.py --case service --workspace {ws}"
  }
}
```

The REST oracle uses an HTTP listener bound to loopback inside the grader.
Keep the sandbox's network isolated from external services.

```sh
python eval/probe_readiness.py --suite eval/evidence/learning-probes/suite.json --config grader.json --preflight
python eval/probe_readiness.py --suite eval/evidence/learning-probes/suite.json --config serving.json --out learning-probes.jsonl
```

The preflight needs no model endpoint. A full live run has nine attempts per
adapter. Report separate bounded, scaffold and free outcomes for each family,
including the stage that failed. If bounded passes and free fails, inspect
the attempted integration before adding more isolated syntax examples.
