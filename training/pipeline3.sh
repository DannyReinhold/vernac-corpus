set -e
export PIP_CACHE_DIR=/workspace/vc-sft/pipcache
cd /workspace/vc-sft/repo/vernac-corpus-2ee9438ff622a2cda94e1113b3e2ea724b644929
echo ===VALIDATE===
python harness/validate.py > /workspace/vc-sft/logs/validate3.log 2>&1 && echo VALIDATE_OK || (echo VALIDATE_FAILED; tail -20 /workspace/vc-sft/logs/validate3.log; exit 1)
echo ===EXPORT===
rm -rf /workspace/vc-sft/export-fresh
python harness/export_sft.py --out /workspace/vc-sft/export-fresh > /workspace/vc-sft/logs/export3.log 2>&1 && tail -3 /workspace/vc-sft/logs/export3.log
echo ===CONVERT===
rm -rf /workspace/vc-sft/sft-chat-fresh
python harness/sft_converter.py --corpus . --export-dir /workspace/vc-sft/export-fresh --out /workspace/vc-sft/sft-chat-fresh > /workspace/vc-sft/logs/convert3.log 2>&1
grep -o '"samples": [0-9]*' /workspace/vc-sft/sft-chat-fresh/report.json | head -10
grep -ci 'failure' /workspace/vc-sft/sft-chat-fresh/report.json || true
echo ===PARITY===
python harness/test_bare_parity.py --sft-chat /workspace/vc-sft/sft-chat-fresh --short-context eval/contexts/short.md --tokenizer /workspace/vc-sft/models/qwen4-35b-a3b/tokenizer-compat > /workspace/vc-sft/dataset/bare-check-3.json 2>&1 && echo PARITY_OK || echo PARITY_FAILED
tail -3 /workspace/vc-sft/dataset/bare-check-3.json
echo ===SWAP===
rm -rf /workspace/vc-sft/sft-chat-old
mv /workspace/vc-sft/sft-chat /workspace/vc-sft/sft-chat-old
mv /workspace/vc-sft/sft-chat-fresh /workspace/vc-sft/sft-chat
echo ===PRETOKENIZE===
cd /workspace/vc-sft
python3 pretokenize.py > logs/pretokenize3.log 2>&1 && tail -12 logs/pretokenize3.log || tail -20 logs/pretokenize3.log
echo PIPELINE3_DONE > /workspace/vc-sft/logs/pipeline3.status
