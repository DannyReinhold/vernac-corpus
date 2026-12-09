# Raw analysis: qwen3-4b-instruct-2507 eval v5 (corpus 03645cc8)

Date: 2026-12-09. Basis: raw/cold/ and raw/warm/ (100 per-ticket captures),
results-cold.jsonl, results-warm.jsonl. Same methodology as raw-analysis.md of
eval-v4 (error classes from ScenarioCli check/test diagnostics).

## Headline
- Cold 22/50 (impl 13/40, repair 5/5, verification 4/5), warm 25/50 = new best.
- First repair conversions of the 4B track: 3 of 25 attempted tickets flipped
  with one daemon-feedback repair turn (ev-acc-026, 031, 038).
- Verdict calibration restored: 046-048 pass cold (v4: 0/3).
- Two cold regressions: aggregate-invariant impl 3/4 -> 0/4,
  permissions-roles 2/4 -> 0/4.

## Error classes, cold implementation failures (25 tickets)

### aggregate-invariant (0/4, v4 3/4 - biggest regression)
- 009: "Unknown readable field 'ton'" x3 - read accessors on a VO field the
  aggregate does not expose (quarry/haulage). Warm attempt 2 got closer
  ("Expected int, got quarry.haulage.Tons") but still fails.
- 010: syntax - bare numeric literal in the aggregate header (harbor/mooring),
  identical error in both runs.
- 011: "Expected a behavior message" (observatory/sightings), identical in warm.
- 012: extraneous '(' in the model file (glacier/trailhead); warm attempt 2
  removed the syntax error but then fails the crew-limit scenarios behaviorally
  (2 of 3 FAILED) - close, but the invariant logic is wrong.
Pattern: the model improvises aggregate header/field-access syntax that the
v5 aggregate tickets exercise. The v4 aggregate curricula seem diluted by the
new gen6 material; the exact shapes (readable fields, behavior messages) need
re-densifying.

### permissions-roles (0/4, v4 2/4)
- 037: model emits VIEW inside the permission block (customs/declaration) - the
  permission grammar has no VIEW keyword. Warm: PASS (repair-free, first attempt).
- 038: "Role keys must be qualified identifiers" (grants/approvals). Warm: PASS
  via repair turn (converted to a proper qualified role key).
- 039: "Unknown Vernac type 'id.toString'" in test rules - Java method chain
  used as a type.
- 040: syntax error in model_rules (census/returns), unchanged after repair.

### recorded-events (0/4, both modes)
- 017/018/020: identical shape - the model writes "recorded <Event> { ... }"
  with ':' / block syntax where the grammar expects "'behavior'" / named fields
  ("mismatched input ':' expecting {',', 'behavior'}"), plus Java-style '.'
  member access. A systematic misremembering of the recorded-event declaration,
  not ticket-specific noise.
- 019: check passed, but generated Java references package laundry.batches.events
  which the generator did not produce - the recorded event was never wired to the
  aggregate behavior.
Still the largest untapped block (4 tickets, one error class).

### entity-collections (impl 0/4, both modes)
- 022/024: invented VO types (FishCount, VehicleCount) used without declaring
  them; warm attempt 2 "fixed" it by using raw int - which the checker then
  rejects ("Entity/aggregate field requires a Vernac domain type").
- 023: Java generic 'Set' as a field type ("Generic field type 'Set' is not
  supported").
- 021: compiles the model but generated Java calls id()/exhibits() accessors that
  the declared fields do not provide; warm attempt 2 partially correct, still
  fails.
The model oscillates between over-invention and under-typing - it does not
know the canonical "declare a VO + list/set of it" pattern for entity collections.

### rest-errors (0/4, both modes)
- 033/034/035: all fail at the same construct - a long mapping/error tail around
  line 47-50 of the REST client mapping (identical syntax-error shape in all
  three tickets, in both modes). One grammar pattern blocks the whole family.
- 036: "Unknown integration failure category: UnavailableRejection" - invented
  rejection category; warm attempt 2 changed the file but hit the syntax wall.

### service-computation / port-adapter (warm conversions!)
- 026 (warm PASS): cold failed with BasketId->ItemId type mismatch in generated
  Java; with daemon diagnostics the model fixed the ID types on retry.
- 031 (warm PASS): first attempt failed, repair turn fixed it.
- 029 (warm PASS, first attempt): cold used an undeclared 'random' variable in
  the adapter; warm used a proper reading.
- 030: "Unknown native binding 'current'" (cold) / missing sensor() accessor
  (warm) - the native-binding vocabulary from the new port exercises is still
  shaky.
- 027: 'Bag' generic field type (warm) vs extraneous 'batches' syntax (cold).

## Repair-turn behavior (warm, 25 attempted)
- 3 conversions (026, 031, 038), 11 unchanged answers (verbatim repeat of the
  failed attempt - the ft6 pattern: the model re-emits the same code despite
  diagnostics), 11 changed-but-still-failed.
- The 11 verbatim repeats concentrate on the syntax-wall families
  (recorded-events, rest-errors, aggregate/permission syntax): when the model
  does not know the correct grammar, the diagnostics do not help it.

## Verdict tickets
- 046/047: PASS both modes, correct evidence-grounded root causes.
- 049: fails both - gives "valid" where "invalid" is expected, with a plausible
  but wrong root cause ("state not declared mut"); still short generations here
  (2s), so 049 is no longer the long-answer instability of v4 - it is now a
  genuine misjudgment.
- 048: PASS cold, FAIL warm (verdict swings to invalid for a valid model).
- 050: PASS cold, FAIL warm (verdict swings to valid for an invalid model).
The paired-verdict training fixed the systematic false-invalid bias of v4
(046-048), but per-ticket verdict variance between runs remains: same model,
same ticket, opposite labels 30 minutes apart. Verdict margin is small.

## Recommendations for the next corpus round
1. Re-densify aggregate-invariant syntax: readable-field access, behavior
   message shape, aggregate header literals (v4 had 3/4 - this regressed).
2. Recorded events: a focused curriculum for the exact "recorded <name>"
   declaration grammar + event-to-aggregate wiring (unlocks 4+ tickets).
3. REST error mapping tail: the one repeated construct at the end of the
   mapping block (unlocks 4 tickets).
4. Entity collections: canonical "VO + list/set" declaration pattern, and the
   generated accessors (id(), collection access) naming.
5. Permissions: VIEW is not a keyword; role-key shape; qualified identifiers.
6. Verdict calibration margin: more paired verdicts near the decision boundary
   (048/050-style) to stabilize the sign of the verdict.
