#!/bin/sh
set -eu

: "${MODEL_DIR:?MODEL_DIR required (locally staged base)}"
: "${DATASET_DIR:?DATASET_DIR required}"
: "${RUN_DIR:?RUN_DIR required (fresh path)}"
: "${LOG_DIR:?LOG_DIR required}"
: "${RATE:?RATE required (USD per hour)}"
TOKENIZER_DIR=${TOKENIZER_DIR:-$MODEL_DIR}
if [ "$TOKENIZER_DIR" = "$MODEL_DIR" ] && [ -d "$MODEL_DIR/tokenizer-compat" ]; then
    TOKENIZER_DIR="$MODEL_DIR/tokenizer-compat"
fi
SCRIPTS=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$LOG_DIR"
exec >> "$LOG_DIR/launcher.log" 2>&1
test -s "$MODEL_DIR/config.json"
test -s "$DATASET_DIR/mix.json"
test -s "$DATASET_DIR/tokenization.json"
export HF_HUB_OFFLINE=1

# Allocate a bounded training process. Pod shutdown and staging are owned by the operator.
limit=$(awk -v rate="$RATE" -v cap="${CAP_USD:-85}" 'BEGIN {
    if (rate <= 0 || cap <= 0 || cap * 3600 / rate < 1) exit 1
    print int(cap * 3600 / rate)
}')
exec timeout --kill-after=30 "$limit" python3 -u "$SCRIPTS/train_lora.py" \
    --base "$MODEL_DIR" --tok "$TOKENIZER_DIR" --data "$DATASET_DIR" \
    --out "$RUN_DIR" --max-len "${MAXLEN:-8192}" --epochs "${EPOCHS:-2}" \
    --lr "${LR:-1e-4}" --micro-bs "${MICRO_BS:-1}" --grad-accum "${GRAD_ACCUM:-4}"
