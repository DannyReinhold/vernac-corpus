# RunPod H200 setup guide (lessons learned, 2026-12-08)

This documents the problems we hit while setting up LoRA fine-tuning for
Qwen4-35B-A3B on a RunPod H200 (pytorch:2.8.0 image, 118 GB model weights)
and the setup that finally worked reliably for generations ft1..ft4.
Everything below was observed in real sessions; none of it is theoretical.

## 1. Pod basics

- Image: `runpod/pytorch:2.8.0-py3.11-cuda12.8.1-cudnn-devel-ubuntu22.04`
  (the torch in it is a DEV build 2.8.0.dev20250319 - this matters, see
  Triton below). H200 SECURE cost about $5.29/h (2026-12); H200 COMMUNITY
  was ~$3.59/h.
- **Stopped on-demand pods can only restart on their own host.** If the
  host's GPUs are taken you get "not enough free GPUs on the host machine"
  - the pod stays stopped until they free up. Terminating loses container
  disk but keeps network/global volume data.
- **RunPod auto-restarts the container after ANY exit**, including crash
  exits. A crashing training script can therefore loop: copy weights
  (~20 min) -> crash -> restart -> copy -> ... at ~$2.3 per cycle. The
  launcher must NOT exit non-zero on failure; it should log DONE only on
  success and `sleep` on failure instead of exiting.
- exec into the pod has a 25-second cap per call; waiting works only via
  `sleep` INSIDE the exec command. `pkill -f <pattern>` kills your own exec
  shell - kill servers by PID instead.
- Pods get a public HTTP port that CHANGES on every start; expose
  `19123/http` and re-read the URL after each boot.

## 2. Model loading: the FUSE volume trap

- The RunPod volume (also global volumes) is **FUSE with direct_io**: no
  page cache. The default `low_cpu_mem_usage` mmap load of 55B weights
  crawls at ~0.5 GB per 23 s over 4-KB page faults.
- **Fix: copy the model to /dev/shm with `cat`, not `cp`** (cp does
  ~35 MB/s on FUSE, cat ~120-160 MB/s). 118 GB takes 18-20 min per
  container boot; guard with "does the last shard already exist" so
  restarts skip the copy. Then load with `--base /dev/shm/qwen4-35b-a3b`.
- **/dev/shm is only 117 GB, the model is 118 GB.** The last shard
  (model-00033, 1.8 GB) overflows /dev/shm ("No space left on device") and
  a naive launcher keeps going with a truncated shard, crashing python.
  **Fix: symlink the last shard to container disk BEFORE the copy**
  (`ln -s /root/model-00033... /dev/shm/qwen4-35b-a3b/model-00033...`);
  the running `cat >` then writes through the symlink onto container disk
  (needs ~2 GB free) and /dev/shm never fills.
- Model load from tmpfs: ~27 s, ~106-118 GB VRAM. From that point
  training is I/O-free.

## 3. Triton / kernel crashes (transformers v5 + Qwen4 MoE)

- Symptom: `RuntimeError: PassManager::run failed` in the first training
  step, while Triton compiles the FLA kernel
  (`kernels-community/fla`, gated_delta_rule) used by Qwen4's
  linear-attention layers. Not OOM, not infra.
- **Root cause: triton 3.3.0 shipped in the image cannot compile the FLA
  kernel against this dev-build torch. `pip install -U triton` (-> 3.9.0)
  fixes it** - the kernel compiles and training runs.
- Harmless fallbacks you WILL see in the logs: `causal_conv1d_fn falls
  back to its reference PyTorch implementation` (much slower but correct)
  and the TRITON_DEFAULT_FP_FUSION warning. Also: `mamba-ssm` has no
  variant for torch 2.8 at all - transformers falls back to the reference
  implementation, online. Do not chase these; only the PassManager error
  above is fatal.
- **The offline trap:** `HF_HUB_OFFLINE=1` turns optional kernel misses
  into HARD errors (no fallback!). Either cache ALL needed kernels
  (`kernels-community/fla`, `activation`, `einops`) on the volume under
  a persistent HF_HOME first, or run online with a `HF_TOKEN` (per-account
  rate limits instead of per-IP).
- **The rate-limit trap:** RunPod IPs are shared; anonymous HF Hub requests
  hit `429 Too Many Requests ... 0/500 requests remaining` and the kernels
  library throws instead of retrying. A frozen log with
  `wchan=request_wait_answer` for minutes means exactly this.
- `kernels` 0.19.1 also has a trust-check trap
  ("could not verify publisher trust status"); the launcher patches it per
  boot (see training/train_launch.sh).
- Debug method that saved us the most money: boot the pod with
  `sleep infinity` (no launcher), then reproduce kernel compilation with
  tiny test tensors via exec (trivial Triton kernel -> fetch kernel ->
  call it) BEFORE paying for a full training attempt.

## 4. transformers v5 breaking changes

- `warmup_ratio` is gone -> use `warmup_steps`.
- `torch_dtype` is gone -> `dtype=torch.bfloat16`.
- `gradient_checkpointing_kwargs` is deprecated (v6: activation
  checkpointing). The training/ scripts include these fixes.

## 5. Tokenizer consistency (training vs serving)

- Qwen4's chat template requires tool_call arguments as dicts; the corpus
  stores them as JSON strings - training/pretokenize.py normalizes this.
- Training AND serving must use the SAME tokenizer-compat build
  (tokenizer-compat + chat_template.jinja, jinja2 >= 3.1.6 required), or
  train/serving prompts drift silently. The BARE parity check in the
  pipeline exists for exactly this.

## 6. Cost control

- The launcher runs as the pod entrypoint with a `CAP_USD` spend cap: a
  watcher kills training when the cap is reached and exits in a way that
  stops the pod (EXITED) - billing stops with it. A pure `sleep infinity`
  pod that nobody stops also bills at full GPU price: stop it explicitly.
- Realistic per-generation budget on a warm pod (corpus pull, gates,
  tmpfs copy, 30-min training, serving, full 50-ticket eval): ~$4-11.
  A cold pod with model download adds ~$2-4.

## 7. Serving + eval pitfalls

- Do NOT start the eval before the server prints "model ready" -
  otherwise you collect 502 artifacts that look like model failures and
  must re-run affected tickets.
- Very long generations (>6 min) on repair tickets can cascade through
  Cloudflare (524) into a runaway that wedges the server; restart the
  server by PID and re-run only the affected tickets. The runner's raw
  captures make it obvious which tickets are infra artifacts vs real
  daemon failures.
- CPU pods (2 vCPU, ~$0.06/h) with the global volume mounted are a cheap
  way to read files off the volume when the GPU host has no capacity.

## 8. Working sequence (what ft3/ft4 actually ran)

1. Boot pod with `sleep infinity`, everything via exec.
2. `pipeline4.sh`: pinned corpus checkout, gates, BARE parity, pretokenize.
3. `tmpfs_copy.sh` (with the shard-33 symlink trick).
4. `watch_then_train4.sh` -> `train_launch.sh` (kernel patches, cost cap)
   -> `train_lora.py` (284 steps, 2 epochs, ~6.5 s/step on H200, best
   checkpoint by dev eval_loss -> run/final_adapter).
5. `serve_eval.py` (vLLM base + adapter), wait for "model ready", then
   the acceptance runner (eval/runner.py) from the eval host.
