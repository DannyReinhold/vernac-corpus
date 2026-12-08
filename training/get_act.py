import os
os.environ["HF_HOME"] = "/workspace/vc-sft/hfhome"
os.environ["TRITON_CACHE_DIR"] = "/root/.triton2"
import time, kernels
ok = False
for attempt in range(12):
    try:
        m = kernels.get_kernel("kernels-community/activation", version=2)
        print("OK activation v2 cached")
        ok = True
        break
    except Exception as e:
        print("attempt", attempt, "fail:", str(e)[:120])
        time.sleep(25)
print("RESULT:", "PASS" if ok else "FAIL")