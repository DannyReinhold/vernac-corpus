#!/bin/sh
# Parameterized SFT training launcher (RunPod pods; works for any model/GPU).
# Everything configurable via environment variables:
#   MODEL_DIR     source dir of the base model (on the shared volume)
#   TOKENIZER_DIR tokenizer dir (defaults to MODEL_DIR)
#   DATASET_DIR   pretokenized dataset dir with train.jsonl/dev.jsonl
#   RUN_DIR       output dir (checkpoints, final_adapter, DONE marker)
#   LOG_DIR       log dir
#   RATE          pod hourly cost in USD for the cost watcher (required)
#   CAP_USD       cost cap; watcher kills training when exceeded (default 85)
#   MAXLEN        max sequence length (default 8192)
#   EPOCHS, LR, MICRO_BS, GRAD_ACCUM  passed through to train_lora.py
#   COPY_TO_RAMDISK  "1" copies the model to local disk first (default for large models)
# Example (A100 pod, qwen3-4b):
#   MODEL_DIR=/workspace/vc-sft/models/qwen3-4b-instruct-2507 \
#   DATASET_DIR=/workspace/vc-sft/dataset-4b RUN_DIR=/workspace/vc-sft/run-4b \
#   LOG_DIR=/workspace/vc-sft/logs4b RATE=2.09 sh train_launch.sh
set -x
export PIP_CACHE_DIR=${PIP_CACHE_DIR:-/workspace/vc-sft/pipcache}
export HF_HOME=${HF_HOME:-/root/hfhome}
export TRITON_CACHE_DIR=${TRITON_CACHE_DIR:-/root/.triton2}
export HF_HUB_OFFLINE=1
MODEL_DIR=${MODEL_DIR:?MODEL_DIR required}
TOKENIZER_DIR=${TOKENIZER_DIR:-$MODEL_DIR}
DATASET_DIR=${DATASET_DIR:?DATASET_DIR required}
RUN_DIR=${RUN_DIR:?RUN_DIR required}
LOG_DIR=${LOG_DIR:?LOG_DIR required}
RATE=${RATE:?RATE required}
CAP_USD=${CAP_USD:-85}
MAXLEN=${MAXLEN:-8192}
EPOCHS=${EPOCHS:-2.0}
LR=${LR:-1e-4}
MICRO_BS=${MICRO_BS:-1}
GRAD_ACCUM=${GRAD_ACCUM:-4}
COPY_TO_RAMDISK=${COPY_TO_RAMDISK:-1}
LOCAL_MODEL=${LOCAL_MODEL:-/root/local-model}
SCRIPTS=$(cd $(dirname $0) && pwd)
exec >> $LOG_DIR/launcher.log 2>&1
echo "=== launcher start $(date -u +%FT%TZ)"
START=$(date +%s)
mkdir -p "$LOG_DIR" "$RUN_DIR"
rm -f "$RUN_DIR/DONE"
( while true; do
  E=$(($(date +%s) - START))
  C=$(awk "BEGIN{print $E*$RATE/3600}")
  if [ -f "$RUN_DIR/DONE" ]; then break; fi
  O=$(awk "BEGIN{print ($C > $CAP_USD) ? 1 : 0}")
  if [ "$O" = "1" ]; then
    echo "COSTCAP hit at $C USD" >> "$LOG_DIR/watch.log"
    pkill -f train_lora.py; sleep 60; exit 0
  fi
  sleep 30
done ) &
WATCH=$!
BASE=$MODEL_DIR
if [ "$COPY_TO_RAMDISK" = "1" ] && [ ! -f "$LOCAL_MODEL/config.json" ]; then
  cp -r "$MODEL_DIR" "$LOCAL_MODEL"
fi
[ -f "$LOCAL_MODEL/config.json" ] && BASE=$LOCAL_MODEL
echo "model ready $(date -u +%T)"
pip install -q -U triton transformers peft accelerate tiktoken jinja2 kernels 2>&1 | tail -1
python3 "$SCRIPTS/patch_transformers_kernels.py" && python3 "$SCRIPTS/prefetch_kernels.py"
cd "$(dirname $RUN_DIR)"
echo "=== train start $(date -u +%FT%TZ)" >> "$LOG_DIR/train.log"
python3 -u "$SCRIPTS/train_lora.py" --base "$BASE" --tok "$TOKENIZER_DIR" \
  --data "$DATASET_DIR" --out "$RUN_DIR" --max-len "$MAXLEN" \
  --epochs "$EPOCHS" --lr "$LR" --micro-bs "$MICRO_BS" --grad-accum "$GRAD_ACCUM" \
  >> "$LOG_DIR/train.log" 2>&1
RC=$?
echo "=== train exit $RC $(date -u +%FT%TZ)" >> "$LOG_DIR/train.log"
if [ "$RC" = "0" ]; then
  touch "$RUN_DIR/DONE"
  kill $WATCH 2>/dev/null
  sleep 5
  exit 0
else
  echo "=== TRAIN FAILED RC=$RC, staying alive for inspection ==="
  kill $WATCH 2>/dev/null
  sleep 3600
fi
