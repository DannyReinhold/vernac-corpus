# Round 4 training input

Run from the corpus root, using the same Qwen tokenizer and chat template
snapshot intended for serving. This recipe produces chat records for the
existing trainer's pretokenizer and a manifest of exact sample IDs and hashes.

```sh
python3 harness/validate.py
python3 harness/test_export_gate.py
python3 harness/export_sft.py --out /path/to/round4/export
python3 harness/sft_converter.py --export-dir /path/to/round4/export \
    --out /path/to/round4/chat --tokenizer "$MODEL_TOKENIZER" --seq-limit 8192
python3 harness/test_bare_parity.py --sft-chat /path/to/round4/chat \
    --short-context eval/contexts/short.md --tokenizer "$MODEL_TOKENIZER" \
    --groups one-shot-eval-protocol-bare one-shot-verdict-protocol-bare workflow-implementation-bare
python3 harness/test_harness_completion.py --sft-chat /path/to/round4/chat \
    --tokenizer "$MODEL_TOKENIZER"
python3 harness/assemble_gen4.py --chat /path/to/round4/chat --out /path/to/round4/input
```

Use `input/train-chat.jsonl` and `input/dev-chat.jsonl` as the pretokenizer
inputs. Keep assistant-only loss masks and `enable_thinking=False`. Save
`input/mix.json` with the run. The split holds out whole invented workspaces,
including their paired repairs and verdicts. The dev workspaces share
template families with the train set. Use dev loss for checkpoint selection
and the independent frozen acceptance suite to measure generalization.

The assembled input has **480 train and 35 dev samples**. The committed
[reference mix](../data/evidence/gen4/mix.json) records the exact IDs and
chat hashes. The 162 additions include 56 combined workspaces, 43 minimal
repairs, 56 paired verdicts, and seven real warm traces with Axiomant
completion targets.

The mix carries forward BARE implementation, BARE diagnosis, warm work,
terminal completion and executed workflow examples. It omits the classic
exercise and planning groups. Keep the 50 frozen acceptance tickets and their
raw outputs out of the training input. Compare compiler success,
scenario success, repair and verification separately. For verification,
retain the historical verdict-only score and additionally review whether each
invalid diagnosis matches the actual daemon error.
