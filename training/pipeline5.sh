#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
: "${MODEL_TOKENIZER:?Set MODEL_TOKENIZER to the local Qwen tokenizer}"
: "${PREP_OUT:?Set PREP_OUT to a new preparation directory}"
tokenizer=$(realpath "$MODEL_TOKENIZER")
mkdir -p "$(dirname "$PREP_OUT")"
mkdir "$PREP_OUT"
out=$(realpath "$PREP_OUT")
cd "$root"
python harness/validate.py
python harness/test_export_gate.py
python harness/export_sft.py --out "$out/export"
python harness/sft_converter.py --export-dir "$out/export" --out "$out/chat" --tokenizer "$tokenizer" --seq-limit 8192
python harness/test_bare_parity.py --sft-chat "$out/chat" --short-context eval/contexts/short.md \
    --tokenizer "$tokenizer" --groups one-shot-eval-protocol-bare one-shot-verdict-protocol-bare workflow-implementation-bare
python harness/test_harness_completion.py --sft-chat "$out/chat" --tokenizer "$tokenizer"
python harness/assemble_gen5.py --chat "$out/chat" --out "$out/input" --mix-profile "${TRAIN_MIX_PROFILE:-qualified}"
python training/pretokenize.py --input "$out/input" --out "$out/dataset" --tokenizer "$tokenizer" --seq-limit 8192
audit_args=(--prep "$out" --strict)
if [[ -n ${BASELINE_MIX_AUDIT:-} ]]; then
    audit_args+=(--baseline "$BASELINE_MIX_AUDIT")
fi
python harness/audit_mix.py "${audit_args[@]}"
cp "$out/mix-audit.json" "$out/dataset/mix-audit.json"
cp "$out/input/split-qualification.json" "$out/dataset/split-qualification.json"
git rev-parse HEAD > "$out/revision"
