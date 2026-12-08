import os
os.environ["HF_HOME"] = "/root/hfhome"
os.environ["TRITON_CACHE_DIR"] = "/root/.triton2"
os.environ["HF_HUB_OFFLINE"] = "1"
print("== PREFLIGHT offline ==")
import kernels
fla = kernels.get_kernel("kernels-community/fla", version=3)
print("fla: cached load OK")
try:
    kernels.get_kernel("kernels-community/einops")
    print("einops: OK")
except Exception as e:
    print("einops:", str(e)[:120])
import torch
B,H,T,K,V = 1,2,16,64,64
q = torch.randn(B,H,T,K, device="cuda", dtype=torch.bfloat16)
k = torch.randn(B,H,T,K, device="cuda", dtype=torch.bfloat16)
v = torch.randn(B,H,T,V, device="cuda", dtype=torch.bfloat16)
g = torch.randn(B,H,T, device="cuda", dtype=torch.float32)
beta = torch.rand(B,H,T, device="cuda", dtype=torch.float32)
o = fla.chunk_gated_delta_rule(q, k, v, g, beta)
print("compile+invoke OK:", type(o).__name__)
print("PREFLIGHT PASS")