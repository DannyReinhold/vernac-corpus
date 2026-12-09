#!/bin/sh
set -e
pip install -q requests > /dev/null 2>&1 || pip3 install -q requests > /dev/null 2>&1
EVAL_DIR=/home/danny/vibe/vc-main5e/vernac-corpus-5e34add45735de26efe574e0f433c3fc77420e04/eval
python $EVAL_DIR/runner.py \
  --eval-dir $EVAL_DIR \
  --config /home/danny/vibe/vc-eval/model-configs/qwen3-4b-v3-ft-warm.json \
  --out /home/danny/vibe/vc-eval/results-4b-v3/qwen3-4b-v3-ft-warm.jsonl \
  --warm --repair-turns 1 --grounded-verification
echo EVAL_DONE_4B_V3_WARM
