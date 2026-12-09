# Eval v5: qwen3-4b-instruct-2507 LoRA-FT on corpus main 03645cc8 (v4-gap-closure)

Run date: 2026-12-09
Config: ft-short - fine-tuned model + short context (contexts/short.md)
Corpus revision: 03645cc810dc7d8bb8c6f3df2ace7743387a61fe (manifest 2.47.0-v4-gap-closure;
adds gen6_hard_skill_implementations (42), benchmark_red_green_repairs (14),
benchmark_paired_verdicts (28), benchmark_extra_repairs (8); 763 exercises;
mix 1213 train / 58 dev, 379,916 supervised tokens, longest 5262)
Serving: vLLM 0.34.0 on RunPod L40S 48GB pod bc7ct17vry94ym (1.09 USD/h),
merged LoRA adapter run-4b-v5 (sha256 e832de4e...03749f), model alias vc-ft-4b
Training: 608 steps / 860 s, train_loss 0.1133, eval_loss 0.1249 (ep1) -> 0.1102 (ep2)
- best 4B losses so far (v4: 0.1337 / 0.1194)
Grading: objective via Vernac 1.0.0 ScenarioCli daemon (docker check/test), no LLM judge

## Results

- Cold (single attempt, --grounded-verification): **22/50 PASS** (impl 13/40, repair 5/5,
  verification 4/5), 0 infrastructure errors
- Warm (persistent ScenarioCli MCP session, --repair-turns 1): **25/50 PASS = NEW BEST**
  (first-attempt 22, 3 repair conversions ev-acc-026/031/038, 11 unchanged repair
  attempts, 0 breakages, 0 infrastructure errors) - first run with warm/cold gap (+3)
  and the first repair conversions of the 4B track (v4 had 0)
- Comparison: v1 16/50, v2 23/50, v3 22/50, v4 24/50 (cold and warm)

### Per skill (across kinds)
Cold:
| skill | pass/total |
|---|---|
| vo-bounds | 7/7 |
| enum-lifecycle | 6/8 |
| aggregate-invariant | 2/6 |
| repository-queries | 4/4 |
| recorded-events | 0/4 |
| entity-collections | 1/5 |
| service-computation | 1/4 |
| port-adapter | 1/4 |
| rest-errors | 0/4 |
| permissions-roles | 0/4 |

Warm:
| skill | pass/total |
|---|---|
| vo-bounds | 7/7 |
| enum-lifecycle | 7/8 |
| aggregate-invariant | 1/6 |
| repository-queries | 4/4 |
| recorded-events | 0/4 |
| entity-collections | 0/5 |
| service-computation | 2/4 |
| port-adapter | 2/4 |
| rest-errors | 0/4 |
| permissions-roles | 2/4 |

### Cold vs warm differences (7 tickets, 5 up / 2 down)
- Up (cold fail / warm pass): ev-acc-007 (enum), 026 (service), 029 (port),
  037, 038 (permissions)
- Down (cold pass / warm fail): ev-acc-048 (verdict swing valid->invalid),
  050 (verdict swing invalid->valid)

### Warm repair turns
25 failed tickets attempted a repair with real daemon diagnostics; 3 conversions
(ev-acc-026 service-computation, 031 port-adapter, 038 permissions-roles),
11 attempts answered with an unchanged answer, 0 breakages.

## Interpretation
- The v4-gap-closure corpus fixed exactly what it targeted:
  - Repair family now 5/5 (was 4/5): first full repair sweep.
  - Verdict tickets 046-048 back to PASS cold (were 0/3 in v4); 046/047 also
    pass warm. The paired-verdict exercises restored evidence-grounded verdicts.
  - Warm mode gains: service-computation 1/4 -> 2/4, port-adapter 1/4 -> 2/4,
    permissions-roles 0/4 -> 2/4 via repair conversions - the model can now use
    daemon diagnostics to fix port/binding/service-result mistakes.
- Regressions vs v4 (cold): aggregate-invariant implementation collapsed 3/4 -> 0/4
  (v5 tickets hit readable-field/behavior-message/syntax pitfalls), permissions-roles
  0/4 (v4 2/4: VIEW keyword in the permission grammar, role-key shape, test-rule syntax).
- recorded-events (recorded event syntax ':' vs 'behavior') and rest-errors
  (long mapping-tail syntax) remain 0/4 in both modes; entity-collections 0/4 impl
  (unknown types / generic field types in entity declarations).
- Verdict instability persists at the margin: 048/050 flip sign between cold and warm
  (same model, same ticket, 30 min apart); 049 still fails both (long generations).

Raw data: raw/cold/ and raw/warm/ (per-ticket captures incl. repair attempts),
results-cold.jsonl, results-warm.jsonl. Training metrics: run5.json,
loss-history-v5.txt, seq-stats-v5.json. Configs and scripts: configs/, scripts/.
Deep analysis: raw-analysis.md.
