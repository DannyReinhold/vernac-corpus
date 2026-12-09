#!/bin/sh
set -x
L=/workspace/vc-sft/logs4b-v5
export PIP_CACHE_DIR=/workspace/vc-sft/pipcache
export HF_HOME=/root/hfhome
root=/workspace/vc-sft/repo-v5/vc-main7
tok=/workspace/vc-sft/models/qwen3-4b-instruct-2507
prep=/workspace/vc-sft/gen9-4b-prep
rm -rf $prep
cd $root
mkdir -p $prep
export HF_HUB_OFFLINE=1
echo ===VALIDATE===
python harness/validate.py > $L/validate5.log 2>&1 && echo VALIDATE_OK || exit 1
echo ===GATE===
python harness/test_export_gate.py > $L/gate5.log 2>&1 && echo GATE_OK || (tail -20 $L/gate5.log; exit 1)
echo ===EXPORT===
python harness/export_sft.py --out $prep/export > $L/export5.log 2>&1 || (tail -20 $L/export5.log; exit 1)
echo ===CONVERT===
python harness/sft_converter.py --export-dir $prep/export --out $prep/chat --tokenizer $tok --seq-limit 8192 > $L/convert5.log 2>&1 || (tail -20 $L/convert5.log; exit 1)
echo ===PARITY===
python harness/test_bare_parity.py --sft-chat $prep/chat --short-context eval/contexts/short.md --tokenizer $tok --groups one-shot-eval-protocol-bare one-shot-verdict-protocol-bare workflow-implementation-bare > $L/parity5.log 2>&1 || (tail -20 $L/parity5.log; exit 1)
echo ===ASSEMBLE===
python harness/assemble_gen5.py --chat $prep/chat --out $prep/input > $L/assemble5.log 2>&1 || (tail -20 $L/assemble5.log; exit 1)
echo ===PRETOKENIZE===
python training/pretokenize.py --input $prep/input --out $prep/dataset --tokenizer $tok --seq-limit 8192 > $L/pretokenize5.log 2>&1 || (tail -20 $L/pretokenize5.log; exit 1)
echo 03645cc810dc7d8bb8c6f3df2ace7743387a61fe > $prep/revision
echo DATA_DONE $(date -u +%FT%TZ)
echo ===PATCH+PREFETCH===
export HF_HUB_OFFLINE=0
python train/patch_transformers_kernels.py >> $L/kernels5.log 2>&1
python train/prefetch_kernels.py >> $L/kernels5.log 2>&1 || exit 1
echo ===TRAIN===
rm -rf /root/qwen3-4b
cp -r $tok /root/qwen3-4b
export HF_HUB_OFFLINE=1
python3 -u training/train_lora.py --base /root/qwen3-4b --tok $tok --data $prep/dataset --out /workspace/vc-sft/run-4b-v5 --max-len 8192 > $L/train5.log 2>&1
RC=$?
echo TRAIN_EXIT_$RC
echo PIPELINE4B_V5_DONE $(date -u +%FT%TZ)
