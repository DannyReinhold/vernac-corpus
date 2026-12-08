#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
: "${VERNAC_BASE:?Set VERNAC_BASE to the intact, locally staged base model}"
: "${MODEL_TOKENIZER:?Set MODEL_TOKENIZER to the tokenizer used in preparation}"
: "${PREP_OUT:?Set PREP_OUT to the completed pipeline5 directory}"
: "${TRAIN_OUT:?Set TRAIN_OUT to a fresh run directory}"
test -s "$PREP_OUT/revision"
test "$(git -C "$root" rev-parse HEAD)" = "$(cat "$PREP_OUT/revision")"
export HF_HUB_OFFLINE=1
exec python -u "$root/training/train_lora.py" \
    --base "$VERNAC_BASE" --tok "$MODEL_TOKENIZER" --data "$PREP_OUT/dataset" \
    --out "$TRAIN_OUT" --max-len 8192 "$@"
