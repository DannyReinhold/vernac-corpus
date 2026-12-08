"""Ensure fla v3 + einops v1 kernels in HF_HOME (fast on container disk), then verify offline."""
import os, time, sys
os.environ.setdefault("HF_HOME", "/root/hfhome")
os.environ.setdefault("TRITON_CACHE_DIR", "/root/.triton2")
import kernels

for repo, kw in [("kernels-community/fla", {"version": 3}), ("kernels-community/einops", {"version": 1})]:
    ok = False
    for attempt in range(30):
        try:
            kernels.get_kernel(repo, **kw)
            ok = True
            print("kernel OK:", repo)
            break
        except Exception as e:
            print("retry", attempt, repo, str(e)[:100])
            time.sleep(20)
    if not ok:
        print("KERNEL PREP FAIL:", repo)
        sys.exit(1)

# offline verification incl. Triton compile
os.environ["HF_HUB_OFFLINE"] = "1"
import torch
fla = kernels.get_kernel("kernels-community/fla", version=3)
B,H,T,K,V = 1,2,16,64,64
q = torch.randn(B,H,T,K, device="cuda", dtype=torch.bfloat16)
k = torch.randn(B,H,T,K, device="cuda", dtype=torch.bfloat16)
v = torch.randn(B,H,T,V, device="cuda", dtype=torch.bfloat16)
g = torch.randn(B,H,T, device="cuda", dtype=torch.float32)
beta = torch.rand(B,H,T, device="cuda", dtype=torch.float32)
fla.chunk_gated_delta_rule(q, k, v, g, beta)
print("KERNEL PREP PASS")