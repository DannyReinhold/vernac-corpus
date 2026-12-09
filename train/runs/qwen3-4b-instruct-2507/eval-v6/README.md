# Eval v6: qwen3-4b-instruct-2507 LoRA-FT on corpus main 9474547e (qualified split)

Run date: 2026-12-09
Config: ft-short - fine-tuned model + short context (contexts/short.md)
Corpus revision: 9474547e3c47b3b2cd16e9ed0bcd02dcd709b1fc ("Qualify the training
split and separate regression from readiness evaluation")
Data preparation: training/pipeline5.sh with the NATIVE Qwen3 tokenizer
(tokenizer_sha256 2da05d7a...bbe39). Pre-GPU audit green:
- mix-audit.json: retention_budget_violations {} (q3-token-budget baseline),
  lineage_overlap 0, exact_shape_overlap 0
- split-qualification.json: 10 historical dev records quarantined
  (train lineage / normalized solution-shape overlap), 48 dev records remain
- Dataset: 1213 train / 48 dev (as expected), 379,916 supervised train tokens,
  longest 5262; dev 14,961 tokens (not comparable to the pre-v6 58-record mix)
Training: identical base model and LoRA recipe to v5 (r=16 alpha=32 lr=1e-4,
2 epochs, bf16, seq 8192, microbatch 1 / grad-accum 4). Checkpoint selected by
eval_loss on the qualified 48-record dev split: epoch1 0.1572 -> epoch2 0.1368
(epoch 2 selected). 608 steps, 1214 s, train_loss 0.1134.
Adapter sha256 f39df5fe...38a622. Serving: vLLM 0.34.0, A100 SXM 80GB community
pod (1.39 USD/h), model alias vc-ft-4b, max-model-len 16384.
Grading: objective via Vernac 1.0.0 ScenarioCli daemon (docker check/test), no LLM judge.
Cold protocol adopted unchanged from the checked-in v5 cold protocol:
temperature 0.2, max_tokens 16384, verdict_max_tokens 384,
--grounded-verification, single attempt, no repair turns (see
results-cold.protocol.json).

## Cold first-attempt result (50 regression tickets)

**25/50 PASS** (v5 cold: 22/50, +3), 0 infrastructure errors.

By kind:
- Implementation: **17/40** (v5: 13/40)
- Repair of given workspaces: **5/5** (full sweep, second run in a row)
- Blind verdict: **3/5** (046/047/048 correct; 049/050 false-valid)
- Evidence-grounded verdict label: **5/5** - the grounded turn labels ALL five
  verdict tickets correctly, including 049/050 where the blind verdict was wrong.
  Ticket grades for verification tickets still require the blind verdict to be
  correct, so 049/050 fail as tickets, but the grounded evidence turn diagnosed
  both correctly (049: "state not declared mut", 050: "wrong aggregate keyword").

Gains vs v5 cold (6): ev-acc-012 (aggregate-invariant), 018 (recorded-events,
first cold implementation pass for the family), 029 + 030 (port-adapter,
first cold double), 037 (permissions-roles), 039 (permissions-roles, first pass).
Losses vs v5 cold (3): ev-acc-028 (service-computation), 031 (port-adapter),
050 (verdict, blind false-valid).

### Per skill (across kinds, cold)
| skill | pass/total | v5 cold |
|---|---|---|
| vo-bounds | 7/7 | 7/7 |
| enum-lifecycle | 6/8 | 6/8 |
| aggregate-invariant | 2/6 | 2/6 |
| repository-queries | 4/4 | 4/4 |
| recorded-events | 1/4 | 0/4 |
| entity-collections | 1/5 | 1/5 |
| service-computation | 0/4 | 1/4 |
| port-adapter | 2/4 | 1/4 |
| rest-errors | 0/4 | 0/4 |
| permissions-roles | 2/4 | 0/4 |

## Interpretation
- The qualified-split run moves implementation breadth: permissions-roles
  0/4 -> 2/4, port-adapter 1/4 -> 2/4 (029 AND 030 pass cold for the first
  time), recorded-events 0/4 -> 1/4 (018), aggregate-invariant 0/4 -> 1/4 (012).
- Single regression: service-computation 1/4 -> 0/4 (028, the lone v5 pass,
  flipped), and 031 (port) / 050 (verdict) flipped down.
- Verdicts: the paired-verdict gains from v5 held (046-048 pass again), and the
  evidence-grounded turn is now 5/5 - the model reads daemon evidence correctly
  even where its blind verdict is wrong. The blind verdict remains the graded
  output; 049/050 are the remaining blind false-valids.
- rest-errors and entity-collections implementations remain 0/4.
- Deviation from docs/next-run.md to flag explicitly: the GPU was rented BEFORE
  the data audit (both reusable L40S/A40 pods were host-blocked and stock was
  vanishing mid-provisioning); the audit was the first action on the pod and
  was green before training started. Warm pass and the private release suite
  were NOT run; cold is the first result for this run.

Raw data: raw/cold/ (50 per-ticket captures). Results and protocol:
results-cold.jsonl, results-cold.protocol.json. Training metrics: run6.json,
loss-history-v6.txt, seq-stats-v6.json. Audit archive: mix-audit.json,
split-qualification.json, revision.txt. Configs and scripts: configs/, scripts/.
