#!/bin/sh
mkdir -p /home/danny/vibe/vc-eval/tmp-ws-ft6short
pip install -q requests > /dev/null 2>&1 || pip3 install -q requests > /dev/null 2>&1
python /home/danny/vibe/vc-main54/eval/runner.py \
  --eval-dir /home/danny/vibe/vc-main54/eval \
  --config /home/danny/vibe/vc-check/qwen4-ft6-short.json \
  --out /home/danny/vibe/vc-eval/out/live12-ft6-short.jsonl \
  --repair-turns 1 --verification-evidence \
  --only ev-acc-001 ev-acc-002 ev-acc-003 ev-acc-004 ev-acc-005 ev-acc-006 ev-acc-007 ev-acc-008 ev-acc-009 ev-acc-010 ev-acc-011 ev-acc-012 ev-acc-013 ev-acc-014 ev-acc-015 ev-acc-016 ev-acc-017 ev-acc-018 ev-acc-019 ev-acc-020 ev-acc-021 ev-acc-022 ev-acc-023 ev-acc-024 ev-acc-025 \
  > /home/danny/vibe/vc-eval/out/live12-ft6-short.log 2>&1
echo DONE_FT6 >> /home/danny/vibe/vc-eval/out/live12-ft6-short.log
