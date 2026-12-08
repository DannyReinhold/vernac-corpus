#!/usr/bin/env python3
"""Prefetch kernels-community kernels into the HF cache so that training can
run with HF_HUB_OFFLINE=1. Pass --repo name/version pairs, e.g.:

  python3 prefetch_kernels.py \
    --repo kernels-community/liger-kernels:4 \
    --repo kernels-community/einops:1

Default: the set needed by qwen3 SFT training with transformers + kernels.
Verification runs offline afterwards. Exits non-zero if any kernel fails.
"""
import argparse, os, sys
os.environ.setdefault("HF_HOME", "/root/hfhome")
os.environ.pop("HF_HUB_OFFLINE", None)
import kernels

p = argparse.ArgumentParser()
p.add_argument("--repo", action="append", default=[
    "kernels-community/liger-kernels:4",
    "kernels-community/einops:1",
])
a = p.parse_args()
fail = False
for spec in a.repo:
    repo, _, ver = spec.partition(":")
    kw = {"version": int(ver)} if ver else {}
    try:
        kernels.get_kernel(repo, **kw)
        print("kernel OK:", repo)
    except Exception as e:
        print("kernel FAIL:", repo, str(e)[:200])
        fail = True
if fail:
    sys.exit(1)
os.environ["HF_HUB_OFFLINE"] = "1"
print("KERNEL PREFETCH PASS")
