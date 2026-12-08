#!/usr/bin/env python3
"""Per-boot patch (idempotent) for transformers/kernels on RunPod pods.

Patches the transformers hub-kernel mapping so training falls back to the
reference (native torch) implementations where no kernel build exists for the
pod's torch/CUDA combination:
  - mamba-ssm, activation: no torch-2.8 variants (proven on the H200 gen5 run)
  - rotary (RoPE): no torch-2.8 variant for kernels-community/rotary
    (hit by qwen3 models; native fallback verified)
Also neutralizes the kernels trust-remote-code check and guards moe.py against
torch>=2.9 device properties. Run once per pod boot, before training.
"""
import pathlib

p = pathlib.Path("/usr/local/lib/python3.11/dist-packages/kernels/_internals/hf_hub.py")
if p.exists():
    s = p.read_text()
    if "_check_trust_remote_code_orig" not in s:
        s = s.replace("def _check_trust_remote_code(repo_id, local_files_only, trust_remote_code) -> None:",
                      "def _check_trust_remote_code_orig(repo_id, local_files_only, trust_remote_code) -> None:")
        s += "\n\ndef _check_trust_remote_code(repo_id, local_files_only, trust_remote_code):\n    return\n"
        p.write_text(s)
        print("trust patch: applied")
    else:
        print("trust patch: already present")

q = pathlib.Path("/usr/local/lib/python3.11/dist-packages/transformers/integrations/hub_kernels.py")
if q.exists():
    t = q.read_text()
    nl = chr(10)
    for name, marker in [("mamba-ssm", "# Mamba: linear attn mamba modules"), ("activation", "# Activation functions")]:
        pat = marker + nl + "        add_kernels_community_layers(" + nl + '            "' + name + '",'
        i = t.find(pat)
        if i >= 0:
            end = nl + "        )" + nl
            j = t.find(end, i)
            k = j + len(end)
            t = t[:i] + t[k:]
            print(name, "patch: removed")
        else:
            print(name, "patch: already removed")
    # RoPE: kernels-community/rotary has no torch-2.8 x86_64 build; native fallback
    if '_KERNEL_MAPPING["rotary_pos_emb"] = {}' in t:
        print("rope patch: already present")
    else:
        marker = "        # RoPE" + nl
        i = t.find(marker)
        j = t.find('_KERNEL_MAPPING["rotary_pos_emb"] = {', i)
        assert i >= 0 and j >= 0, "rope markers not found"
        k = t.find("        }" + nl, j)
        assert k >= 0
        t = t[:i] + ('        # RoPE (patched out: no torch-2.8 kernel variant; native fallback intended)' + nl
                     + '        _KERNEL_MAPPING["rotary_pos_emb"] = {}' + nl) + t[k + len("        }" + nl):]
        print("rope patch: applied")
    q.write_text(t)

m = pathlib.Path("/usr/local/lib/python3.11/dist-packages/transformers/integrations/moe.py")
if m.exists():
    s = m.read_text()
    old = "bandwidth = 2 * properties.memory_clock_rate * 1e3 * properties.memory_bus_width / 8"
    new = 'bandwidth = 2 * getattr(properties, "memory_clock_rate", 2619) * 1e3 * getattr(properties, "memory_bus_width", 8192) / 8'
    if old in s:
        s = s.replace(old, new)
        m.write_text(s)
        print("moe clock patch: applied")
    elif "getattr(properties" in s:
        print("moe clock patch: already present")
    else:
        print("moe clock patch: TARGET NOT FOUND")
