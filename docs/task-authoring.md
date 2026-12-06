# Authoring tasks

## What makes a good task

- **One clear skill**: syntax, invariant design, query design, event design,
  port design, error translation, daemon-driven repair, migration care.
- **Daemon-checkable**: the acceptance criteria must be expressible as
  "compiler accepts it" plus "these scenarios pass". Anything subjective
  (naming quality) may be a requirement but never the only check.
- **Generic domain**: library, freight, bike rental, orchard, archive.
  Never a recognizable real system.
- **Difficulty bands**:
  - `easy`: single file, one aggregate or a few value objects, direct scenarios.
  - `medium`: aggregate + policy + repository/usecase, or events with a listener.
  - `hard`: ports/adapters, declarative error translation, multi-step repair,
    migration-adjacent reasoning.
- **Honest splits**: assign `split` when the task is created. Sibling tasks
  (same trap, different domain) go to the same split.

## Task file contract

- `tasks/<id>/task.json` validates against `schema/task.schema.json`.
- Golden solution lives in `solutions/<id>/` and mirrors what a wizard project
  would contain under `src/main/vernac/...` and `src/test/vernac/...`.
- Every solution must compile and pass its scenarios against the Vernac 1.0.0
  daemon. Until then `daemon_verified` stays `false` and the task is a draft.

## Anti-pattern generator

Known model failure modes make good tasks; a few recurring ones:

- String predicates: blank text must be rejected via `require !(self string isBlank) else CODE.`, not Java calls.
- IDs and longs: plain literals are `int`; long literals need the `L` suffix.
- Queries: absent fields match neither `=` nor `!=`; use `is absent`.
- Repository lists: `order by` requires a declared `list` on the aggregate.
- Usecases: imports of other-namespace types must be explicit.
- Ports: entities/aggregates are never port payloads; wrap raw values.
- Errors: business rejection needs a declared enum value, not a string.
