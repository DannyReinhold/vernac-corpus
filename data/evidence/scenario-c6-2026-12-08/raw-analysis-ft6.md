# Gen 6 (ft6-short) analysis - 2026-12-09

## Headline

ft6-short: 16/50 final (15/50 first-attempt) vs ft5 13/50. The Gen-6 corpus
(763 exercises: 42 hard skills, red-green repairs, BARE verdict calibration)
delivered exactly where it aimed - repairs 0/5 -> 4/5, verdicts 0/3 -> 3/3,
recorded-events 0/4 -> 2/4, first hard-skill pass ever (030, via its repair
turn) - but paid with regressions on the simple bases: vo-bounds 4/4 -> 1/4,
aggregate 2/4 -> 1/4, repository-queries 1/4 -> 0/4, verification verdicts
2/2 -> 0/2.

## The "and"-drift (vo-bounds regression)

001, 002, 004 all failed the same way: ft6 merged the two bound checks into
one require with the English keyword and a single label:

    require (self intValue >= 1) and (self intValue <= 500) else VisitorCountOutOfRange.

The daemon rejects this (vernac.syntax, mismatched input at the and). Danny's
follow-up question - would parenthesizing the whole expression fix it? - was
verified against the real compiler: NO. The parenthesized form fails with the
same error; the token list shows '&&' is the only conjunction in expression
position. The &&-form IS valid:

    require (self intValue >= 1) && (self intValue <= 500) else VisitorCountOutOfRange.  -> valid

(However the acceptance tickets demand DISTINCT error labels per bound, so the
ticket-conform solution remains two separate require statements - ft5's form.)

The corpus does NOT contain the and-form (checked data/ and the pretokenized
gen6-prep dataset: zero matches). The base model produces it too (visible in
scenario-c base raw captures), so this is a native Qwen4 prior that ft5 had
suppressed and ft6 partially lost, most likely through dilution: the Gen-6 mix
(708 samples, heavy on hard skills / repairs / verdicts) gives the simple
two-require vo-bounds pattern relatively less weight than Gen 5 (566 samples).
Note 003 passed, so the form is still available - it is retrieval instability,
not loss.

Repair turns did NOT recover 001/002/004: given the real syntax diagnostics,
ft6 repeated the merged form and in 002 even dropped the test file and
introduced a second invalid keyword (require not (...) - 'not' is not a
keyword; correct is !(...)). Gen-5's "repair makes it worse" pattern persists
on this error class.

## Verdict calibration swung through

ft5 failed 046-048 with false-invalid verdicts (invented diagnoses on valid
models); Gen 6 trained 28 paired verdicts to fix this. It worked: 046/047/048
all pass now. But 049/050 regressed the opposite way: ft6 answers "valid" on
genuinely broken workspaces (049: Unknown mutable field 'state' - aggregate
field not declared mut; 050: syntax error). The calibration moved along the
ROC curve instead of lifting it: fewer false negatives, more false positives.
Next calibration round needs false-valid-heavy pairs (broken model, plausible
surface) to balance both sides.

## Warm probe (partial)

--warm (persistent ScenarioCli MCP session per ticket, one session across
attempts, docker-based mcp_argv on prod02) was validated with a smoke test
(ev-acc-003 pass in 27s) and then run on both blocks. Aborted after 13 tickets
(runtime). Early signal with the usual small-n caution:

- 001 fail (identical to cold), 002 fail, 003 pass, 004 fail, 005 pass,
  006 FAIL (cold: pass), 007 pass -> warm 3/7 vs cold 4/7
- 026-029 fail (as cold), 030 FAIL (cold: pass via repair; the warm repair
  failed), 031 fail -> warm 0/6 vs cold 1/6

The persistent session did not help on the observed subset and flipped two
previously passing tickets. Not conclusive, but no warm advantage visible.

## Grading statistics (both blocks, cold)

- tickets: 50, passed: 16, failed: 34, first_passed: 15,
  infrastructure_errors: 0, repair_turns: 1
- repair conversions: exactly one (030); zero breakages via repair.

## Recommendations for Gen 7

1. vo-bounds stability: re-densify the two-require pattern (ft5-level weight)
   alongside the hard-skill packs; add an explicit &&-vs-and exercise family
   (the &&-form is valid and now daemon-verified - document it in the corpus
   as a legal alternative where labels allow it).
2. Verdict calibration: add false-valid pairs (broken model, clean surface) to
   the paired-verdict set so 049/050-style tickets stop swinging.
3. Repair turns: the repair prompt needs to push the model to re-read its own
   workspace files before answering; on 001/002/004 the model repeated its
   first-attempt mistake verbatim.
4. Warm mode: keep the harness capability, but re-measure only after (1)-(3);
   the current signal does not justify its runtime cost (~2.3 min/ticket).
