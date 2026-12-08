# Round 3 training input

Run the export and converter from this checkout. Use the same Qwen tokenizer and
chat template snapshot for both training and serving. Start from the base
checkpoint for this run.

```sh
python3 harness/validate.py
python3 harness/test_export_gate.py
python3 harness/export_sft.py --out /path/to/round3/export
python3 harness/sft_converter.py --export-dir /path/to/round3/export \
    --out /path/to/round3/chat --tokenizer "$MODEL_TOKENIZER" --seq-limit 8192
python3 harness/test_bare_parity.py --sft-chat /path/to/round3/chat \
    --short-context eval/contexts/short.md --tokenizer "$MODEL_TOKENIZER" \
    --groups one-shot-eval-protocol-bare one-shot-verdict-protocol-bare workflow-implementation-bare
python3 harness/test_harness_completion.py --sft-chat /path/to/round3/chat \
    --tokenizer "$MODEL_TOKENIZER"
```

Use these six converter outputs as the starting mix.

| File | Samples | Rendered tokens |
| --- | ---: | ---: |
| `one-shot-eval-protocol-bare.jsonl` | 265 | 187,945 |
| `one-shot-verdict-protocol-bare.jsonl` | 12 | 7,867 |
| `worker-multiturn.jsonl` | 52 | 166,650 |
| `worker-harness-completion.jsonl` | 16 | 32,843 |
| `workflow-implementation.jsonl` | 3 | 2,417 |
| `workflow-implementation-bare.jsonl` | 5 | 2,818 |
| Total | 353 | 400,540 |

Render with `enable_thinking=False` and preserve the assistant-only per-message
`loss_mask`. Tool arguments are objects in converter output for the Qwen
template. Normalize at the API boundary if the API expects argument strings.
The total includes tool outputs and context and is therefore larger than the
supervised token count. The longest sample is 5,446 tokens, with 1,393 for BARE.

The 184 active language drills represent variants of 23 families. Some suites
exercise validation without exercising the port, service or event named by the
ticket. The 14 inbound HTTP and DTO examples have generated-code evidence.
The five BARE workflows cover service delegation, port configuration, event
routing, PATCH states and HTTP behavior.
The six new warm traces cover an observed failed check, isolated overlay edit,
affected scenarios, publishing and saved-state verification. Their transcripts
come from Vernac MCP. The client writes the checked patch to disk before the
saved-state check. Their completion turns and those of three discovery traces
use the native [Axiomant schema](../schema/axiomant/submit-verdict.json). The
converter moves these nine traces into the completion group so each trace
appears once. Seven authored decision drills cover producer failure, review
passes, and both reviewer roles with both rework outcomes. The completion
group trains a single terminal tool call in its own assistant turn. Each
authored terminal target reflects the recorded evidence or the drill's stated
situation. Production execution of these calls is outside this replay.

Acceptance tickets stay frozen and outside training and checkpoint selection.
For final acceptance, keep the same Axiomant serving configuration and compare
paired ticket results, compile rate for implementation and repair, and
end-to-end pass rate. Dev loss measures checkpoint fit.
