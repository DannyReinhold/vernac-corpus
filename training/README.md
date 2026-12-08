> For new runs, use the [Gen 5 pipeline](../docs/round5.md). The workflow below records the historical RunPod setup.

# Training pipeline (H200 / RunPod)

This directory contains the complete LoRA fine-tuning stack used for the
Vernac domain model generations (ft1..ft4) on a single NVIDIA H200
(RunPod, pytorch:2.8.0 image, Qwen/Qwen4-35B-A3B base, BF16 LoRA r=16
alpha=32, 2 epochs, microbatch 1, grad-accum 4, seq 8192).

## Flow

1. `pipeline4.sh` - pull the pinned corpus checkout, run the repo gates
   (validate, export, BARE parity), pretokenize (train/dev), write
   `logs/pipeline4.status`.
2. `tmpfs_copy.sh` - copy model weights + tokenizer-compat to /dev/shm
   (the FUSE volume has no page cache; see
   [docs/runpod-h200-setup.md](../docs/runpod-h200-setup.md) for the
   shard-33 symlink trick).
3. `watch_then_train4.sh` -> `train_launch.sh` - launcher with cost cap
   (CAP_USD env), per-boot kernel patches, then `train_lora.py`.
4. `train_lora.py` - the training loop (transformers v5 Trainer, LoRA,
   load_best_model_at_end by dev eval_loss, saves run/final_adapter).
5. `serve_eval.py` (originally serve-eval3.py) - vLLM serving of base +
   adapter on port 19123 for the acceptance eval. The bearer token is read
   from the VCF_API_KEY environment variable.

Helpers: `pretokenize.py` (chat serialization + loss mask, Qwen4
tokenizer-compat), `seq_measure.py` (sequence stats), `preflight.py`,
`ensure_kernels.py` / `patch_kernels.py` / `get_act.py` (kernel cache
preparation), `watch_then_train*.sh` (watcher variants).
`pipeline2.sh`/`pipeline3.sh` are the earlier iterations of the pipeline
and kept for history.

## Environment-specific paths

The scripts reference the pod paths used during training
(/workspace/vc-sft, /dev/shm/qwen4-35b-a3b, /root/hfhome). They are not
portable out of the box; treat them as the reference implementation of a
working setup and adapt paths to your environment.
