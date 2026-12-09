# Qwen3 4B hard-skill curriculum

The v3 cold run failed all sixteen implementation tickets for entity
collections, service computation, REST errors and permissions/roles.
Fourteen failed before generated Java compilation. The remaining two
used Java calls on undeclared accessors. Aggregate invariants also
regressed. The first-draft answers here teach the affected contracts
on independent domains, with no acceptance-ticket prompts or files.

| Family | First drafts | Focused completions | Actual diagnostic repairs |
|---|---:|---:|---:|
| Declared entity collections | 8 | 8 | 8 |
| Computation over collections | 8 | 8 | 8 |
| REST error behavior | 8 | 8 | 8 |
| Permissions and use-case bindings | 8 | 8 | 8 |
| Aggregate invariant retention | 8 | 8 | 8 |

A first draft delivers the model and its scenarios. A completion adds
one file to a supplied scaffold while keeping the types and scenarios in
the other files. The repair presents the broken saved workspace and
requests a minimal model-file correction. The dataset additionally
renders each repair as a feedback conversation; the broken output and
observed diagnostics are context, with loss only on the correct patch.

The runtime transcript covers the full implementation targets using
generated Java, including collection invariants after rejection, empty
and filled services, typed HTTP errors and default behavior, and guard
and repository behavior under allowed and denied access. Model hashes
bind the external assertions to the exact first-draft answers. The
completions and repairs carry their own ScenarioCli verification.
The service and authorization faults include generated-Java failures
as well as Vernac diagnostics.

Replay using Vernac 1.0.0 and Java 25 with the existing corpus JVM
dependency set:

```sh
python data/evidence/hard-skills-v4/replay.py --java "$VERNAC_JAVA" --classpath "$VERNAC_TEST_CLASSPATH"
```

For the next 4B run, measure the four target families in a matched cold
first-attempt run. Keep aggregate-invariant results visible separately so
a gain on a hard family cannot hide a new regression. Record repair
conversions as a separate outcome. The existing frozen tickets remain
untouched; repeated iteration against them makes a new independent
project or benchmark suite useful for judging deployment readiness.
