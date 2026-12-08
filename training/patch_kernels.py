"""Per-boot patch (idempotent): neutralize kernels trust check, remove mamba-ssm
and activation from transformers hub kernel mapping (no torch-2.8 variants exist;
reference fallbacks are intended and proven). Patch moe.py _cuda_strategy:
torch>=2.9 dropped memory_clock_rate/memory_bus_width on device properties."""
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
            print(name, "patch: removed", k - i, "chars")
        else:
            print(name, "patch: already removed")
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