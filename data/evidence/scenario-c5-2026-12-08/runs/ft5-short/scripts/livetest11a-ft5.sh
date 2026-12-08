#!/bin/sh
mkdir -p /home/danny/vibe/vc-eval/tmp-ws-ft5short
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-ft5-short.json --out /home/danny/vibe/vc-eval/out/live11-ft5-short.jsonl --only ev-acc-001 ev-acc-002 ev-acc-003 ev-acc-004 ev-acc-005 ev-acc-006 ev-acc-007 ev-acc-008 ev-acc-009 ev-acc-010 ev-acc-011 ev-acc-012 ev-acc-013 ev-acc-014 ev-acc-015 ev-acc-016 ev-acc-017 ev-acc-018 ev-acc-019 ev-acc-020 ev-acc-021 ev-acc-022 ev-acc-023 ev-acc-024 ev-acc-025 > /home/danny/vibe/vc-eval/out/live11-ft5-short.log 2>&1
echo DONE_FT5_BLOCK1 >> /home/danny/vibe/vc-eval/out/live11-ft5-short.log
