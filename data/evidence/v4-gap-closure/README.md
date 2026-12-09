# Remaining v4 gaps

These exercises use independent domains with no frozen acceptance inputs.

| Family | First drafts | Diagnostic repairs | Independent runtime assertions |
|---|---:|---:|---:|
| Non-REST ports | 6 | 6 | 18 |
| Native scope and enum qualification | 6 | 6 | 18 |
| Compound service results | 6 | 6 | 18 |

Port fixtures connect the use case, port, configuration and adapter. The
probes inject offsets, exercise clamping or scaling and cover a native
keyword construction passed through a value-object port argument.
Replayed faults include a forbidden raw result in a port signature,
construction in the wrong syntax and an unknown configuration accessor.

Native fixtures reuse a local binding, a field reached through self and
a qualified enum member in the same behavior. Runtime probes verify the
transition and two rejection paths with unchanged state. Each repaired
native workspace also produces a pair of blind and grounded verdicts
derived from the actual compiler outcomes.

Service fixtures load through the declared repository, compute over a
declared entity collection, and return a compound result with the input
aggregate ID and a declared score type. Probes verify empty and mixed
collections and the exact result. Red/green examples cover an undeclared
score type and incorrect generated Result factory arity.

Replay against the existing JDK 25 and Vernac 1.0.0 classpath:

```sh
python data/evidence/v4-gap-closure/build_pack.py --java "$VERNAC_JAVA" --classpath "$VERNAC_TEST_CLASSPATH"
python data/evidence/v4-gap-closure/native_verdicts.py
```

All old tickets remain frozen. Their next run should report the three
implementation groups independently, without using the supplementary
runtime assertions to retroactively raise historical acceptance scores.
