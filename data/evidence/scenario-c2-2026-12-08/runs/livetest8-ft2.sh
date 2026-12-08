#!/bin/sh
mkdir -p /home/danny/vibe/vc-eval/tmp-ws-ft2short /home/danny/vibe/vc-eval/tmp-ws-ft2full
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-ft2-short.json --out /home/danny/vibe/vc-eval/out/live8-ft2-short.jsonl > /home/danny/vibe/vc-eval/out/live8-ft2-short.log 2>&1
echo DONE_FT2_SHORT >> /home/danny/vibe/vc-eval/out/live8-ft2-short.log
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-ft2-full.json --out /home/danny/vibe/vc-eval/out/live8-ft2-full.jsonl > /home/danny/vibe/vc-eval/out/live8-ft2-full.log 2>&1
echo DONE_FT2_FULL >> /home/danny/vibe/vc-eval/out/live8-ft2-full.log
