#!/bin/sh
set -e
pip install -q requests > /dev/null 2>&1 || pip3 install -q requests > /dev/null 2>&1
EVAL_DIR=/home/danny/vibe/vc-main6/vernac-corpus-d63ba6c0c43a0d1a540fda89fa22d0765cd85ea5/eval
python $EVAL_DIR/runner.py \
  --eval-dir $EVAL_DIR \
  --config /home/danny/vibe/vc-eval/model-configs/qwen3-4b-v4-ft-warm.json \
  --out /home/danny/vibe/vc-eval/results-4b-v4/qwen3-4b-v4-ft-warm.jsonl \
  --warm --repair-turns 1 --grounded-verification
echo EVAL_DONE_4B_V4_WARM
