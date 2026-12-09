#!/bin/sh
set -x
L=/workspace/vc-sft/logs4b-v3
export PIP_CACHE_DIR=/workspace/vc-sft/pipcache
export HF_HOME=/root/hfhome
root=/workspace/vc-sft/repo-v3/vc-main5e
tok=/workspace/vc-sft/models/qwen3-4b-instruct-2507
prep=/workspace/vc-sft/gen7-4b-prep
rm -rf $prep
cd $root
mkdir -p $prep
export HF_HUB_OFFLINE=1
echo ===VALIDATE===
python harness/validate.py > $L/validate3.log 2>&1 && echo VALIDATE_OK || exit 1
echo ===GATE===
python harness/test_export_gate.py > $L/gate3.log 2>&1 && echo GATE_OK || (tail -20 $L/gate3.log; exit 1)
echo ===EXPORT===
python harness/export_sft.py --out $prep/export > $L/export3.log 2>&1 || (tail -20 $L/export3.log; exit 1)
echo ===CONVERT===
python harness/sft_converter.py --export-dir $prep/export --out $prep/chat --tokenizer $tok --seq-limit 8192 > $L/convert3.log 2>&1 || (tail -20 $L/convert3.log; exit 1)
echo ===PARITY===
python harness/test_bare_parity.py --sft-chat $prep/chat --short-context eval/contexts/short.md --tokenizer $tok --groups one-shot-eval-protocol-bare one-shot-verdict-protocol-bare workflow-implementation-bare > $L/parity3.log 2>&1 || (tail -20 $L/parity3.log; exit 1)
echo ===ASSEMBLE===
python harness/assemble_gen5.py --chat $prep/chat --out $prep/input > $L/assemble3.log 2>&1 || (tail -20 $L/assemble3.log; exit 1)
echo ===PRETOKENIZE===
python training/pretokenize.py --input $prep/input --out $prep/dataset --tokenizer $tok --seq-limit 8192 > $L/pretokenize3.log 2>&1 || (tail -20 $L/pretokenize3.log; exit 1)
echo 5e34add45735de26efe574e0f433c3fc77420e04 > $prep/revision
echo DATA_DONE $(date -u +%FT%TZ)
echo ===PATCH+PREFETCH===
export HF_HUB_OFFLINE=0
python train/patch_transformers_kernels.py >> $L/kernels3.log 2>&1
python train/prefetch_kernels.py >> $L/kernels3.log 2>&1 || exit 1
echo ===TRAIN===
rm -rf /root/qwen3-4b
cp -r $tok /root/qwen3-4b
export HF_HUB_OFFLINE=1
python3 -u training/train_lora.py --base /root/qwen3-4b --tok $tok --data $prep/dataset --out /workspace/vc-sft/run-4b-v3 --max-len 8192 > $L/train3.log 2>&1
RC=$?
echo TRAIN_EXIT_$RC
echo PIPELINE4B_V3_DONE $(date -u +%FT%TZ)
