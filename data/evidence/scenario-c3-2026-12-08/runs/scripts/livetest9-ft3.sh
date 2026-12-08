#!/bin/sh
mkdir -p /home/danny/vibe/vc-eval/tmp-ws-ft3short
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-ft3-short.json --out /home/danny/vibe/vc-eval/out/live9-ft3-short.jsonl --only ev-acc-001 ev-acc-002 ev-acc-003 ev-acc-004 ev-acc-005 ev-acc-006 ev-acc-007 ev-acc-008 ev-acc-009 ev-acc-010 ev-acc-041 ev-acc-042 ev-acc-046 ev-acc-047 ev-acc-048 > /home/danny/vibe/vc-eval/out/live9-ft3-short.log 2>&1
echo DONE_FT3_SHORT >> /home/danny/vibe/vc-eval/out/live9-ft3-short.log
