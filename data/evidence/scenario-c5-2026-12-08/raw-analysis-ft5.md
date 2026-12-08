# Raw analysis: ft5-short (Gen 5) - 2026-12-08

Quantitative failure-class analysis of the ft5-short acceptance run (13/50),
based on the 50 per-ticket raw captures in raw/qwen4-ft5-short/ and the two
block result files in runs/ft5-short/.

## 1. Corrected pass attribution (per-ticket jsonl ground truth)

Implementation passes (11): 001-008, 010, 011, 016
- vo-bounds 4/4 (001-004) - full sweep, incl. 003 (ft4 scenario-id near-miss fixed)
- enum-lifecycle 4/4 (005-008) - full sweep, held from Gen 4
- aggregate-invariant 2/4 (010, 011) - 010 and 011 recovered vs ft4
- repository-queries 1/4 (016) - FIRST repository-queries pass ever
Repair passes: none (0/5)
Verification passes (2): 049, 050 (both invalid-on-invalid, correct)

Note: this file corrects the first version of the README, which had swapped
the 010/011 (aggregate-invariant) and 016 (repository-queries) attributions.

## 2. Pair vs ft4-short (10/50)

Won: 003 (scenario-id near-miss -> exact ids), 010 (fail -> pass),
     011 (fail -> pass), 016 (fail -> pass)
Lost: 012 (pass -> fail)
Net: +3 tickets. Best SFT generation so far; first to beat base-full (11/50).

## 3. Failure classes (37 fails)

### 3.1 Construct grammar in the 7 uncovered domains (dominant, ~20 fails)

- port-adapter 029-032: identical error in all four tickets:
  "mismatched input 'returns' expecting {',', 'validates', 'behavior'}" -
  systematic port-method grammar error (returns placement), unchanged vs ft4.
- rest-errors 033-036: rest block layout errors (033: 'base' before
  configuration/behavior/rest/mapping/schema; 034-036 construct keyword
  confusion in the rest area).
- permissions-roles 037-040: requires/permission block layout (037: permission
  declaration inside requires block; 039: '{' after permission items), 038
  separate JSON protocol fail (see 3.4), 040 general syntax.
- recorded-events 017-020: 017 passes model check but fails generated-Java
  compile (';' expected in behavior body); 018 'letevent' keyword blend;
  019/020 construct keyword position errors.
- entity-collections 021-024: 021/026-family unmarked Java bodies (daemon
  suggests migrate-java-bodies), 022/023 keyword position, 024 aggregate
  field list ',' after constructor.
- service-computation 025-028: 025 keyword position, 026 unmarked Java body,
  027 keyword-message syntax, 028 missing-whitespace native expression
  ('letplatform=selfplatformRepositorybyId:').
- repository-queries 013-015: 013 'when present' applied to a non-comparison,
  014 duplicate type declaration (list collision), 015 order-by on an optional
  singleton query. 016 passes - the find-form itself worked once.

Conclusion: the corpus audit from ft4 holds - without daemon-verified drill
packs for these forms, the BARE model invents adjacent-but-wrong grammar.
The 010/011/016 wins show the base constructs stabilize; the domain-specific
forms do not.

### 3.2 Repair tickets 041-045 (0/5) - the Gen 5 focus did not transfer

All five repairs made the workspace WORSE or introduced new errors:
- 041 gala/performances: "Unknown mutable field 'name'" (invented mutability)
- 042 exhibits/crowds: "Unknown mutable field 'size'" (invented mutability)
- 043 rentals/gear: "mismatched input ';' expecting '{'" (value-validates
  body braces)
- 044 lessons/slots: same ';' expecting '{' form
- 045 clinics/vitals: "mismatched input '{' expecting {'=', '('}"

Interpretation: the gen5 diagnostic-recovery track (24 replayed error classes,
67 chat records, 16 warm overlay repair sessions) trains repair INSIDE a warm
multi-turn session with daemon feedback. The eval repair tickets are BARE
one-shot: no feedback loop, single-shot full-file rewrite. The model regresses
to the same invented syntax it uses for implementation (mutable-field
invention, value-body braces) - i.e. the repair failure is the same grammar
deficit as 3.1, not a missing repair skill per se. Gen 6 should ship BARE
one-shot repair drills (broken workspace in the ticket, fixed file as the
answer) for exactly these error classes, not more warm sessions.

### 3.3 Verdict calibration 046-048 (unchanged invalid-on-valid)

All three valid workspaces are declared invalid with INVENTED daemon
diagnostics that the real daemon never produced:
- 046: "Unknown namespace segment: order"
- 047: "No value found for property 'name' in namespace 'domain'"
- 048: "Unknown keyword 'value' in declaration 'Money'"
Same over-sceptical pattern as ft3/ft4; balanced verdict drills have now
failed to transfer in two generations. Gen 6 needs BARE-context verdict
calibration drills whose root_cause format matches what a real daemon
diagnostic looks like - the model appears to hallucinate plausible-sounding
diagnostics instead of reasoning about the (valid) workspace.

### 3.4 Protocol error 038 (1 fail)

Permissions ticket failed with "json parse: Invalid \escape at char 600":
the model emitted a literal backslash before a space ("\\ repository
GrantRepository") - a JSON escaping bug inside the file content, first
occurrence of this failure class in the SFT series (0 protocol fails in ft4).

### 3.5 Regression 012

ft4 passed 012; ft5 fails with "mismatched input ';' expecting '{'" at the
aggregate value-boundary - the same construct-boundary form that regressed
009 in ft4. Construct-boundary syntax remains unstable across generations;
both tickets are candidates for dedicated boundary drills.

## 4. Gen 6 priorities (evidence-based)

1. BARE one-shot repair drills for the observed error classes (041-045
   pattern: invented mutability, value-body braces) - replaces warm-session
   recovery training that did not transfer.
2. The 7 uncovered domains from the ft4 audit (port grammar returns-placement,
   rest block layout, permissions requires layout, events, collections,
   service keyword-message, repository when-present/singleton) - daemon-
   verified drill packs, still missing.
3. BARE verdict-calibration drills with real daemon diagnostic formats.
4. Construct-boundary syntax (009/012 family).
5. JSON escaping hygiene (038).

Eval tickets and FROZEN digests untouched.
