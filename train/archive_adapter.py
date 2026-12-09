"""Publish a verified adapter copy to operator-supplied persistent storage."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def files_beneath(root):
    paths = sorted(root.rglob("*"))
    if any(path.is_symlink() for path in paths):
        raise ValueError(f"{root}: symlinks are not allowed in an adapter archive")
    return [path for path in paths if path.is_file()]


def archive(run, storage, label, base_revision):
    source = run.resolve()
    target = storage.resolve() / label
    if target.is_relative_to(source) or source.is_relative_to(target):
        raise ValueError("archive destination and source must be separate")
    if target.exists():
        raise FileExistsError(f"archive already exists: {target}")
    manifest = source / "training-provenance.json"
    provenance = json.loads(manifest.read_text())
    adapter = source / "final_adapter"
    weights = adapter / "adapter_model.safetensors"
    if not (source / "DONE").is_file() or sha(weights) != provenance["result"]["adapter_sha256"]:
        raise ValueError("source adapter is incomplete or does not match training provenance")
    files = [manifest, *files_beneath(adapter)]
    for name in ("mix.json", "tokenization.json", "mix-audit.json", "split-qualification.json"):
        if (source / name).is_file():
            files.append(source / name)
    expected = {path.relative_to(source).as_posix(): sha(path) for path in files}
    with tempfile.TemporaryDirectory(prefix=".staging-", dir=storage) as temp:
        staging = Path(temp) / "bundle"
        staging.mkdir()
        for path in files:
            dest = staging / path.relative_to(source)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        for name, digest in expected.items():
            if sha(staging / name) != digest:
                raise ValueError(f"read-back hash mismatch: {name}")
        receipt = {"schema": 1, "label": label, "base_revision": base_revision,
                   "verified_utc": datetime.now(timezone.utc).isoformat(),
                   "adapter_sha256": expected["final_adapter/adapter_model.safetensors"], "files": expected}
        (staging / "archive-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        staging.rename(target)
    return target, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--storage", type=Path, required=True, help="Existing persistent mount outside the RunPod filesystem")
    parser.add_argument("--label", required=True)
    parser.add_argument("--base-revision", required=True)
    args = parser.parse_args()
    if not args.storage.is_dir() or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", args.label):
        parser.error("provide an existing archive root and a simple label")
    try:
        target, receipt = archive(args.run, args.storage, args.label, args.base_revision)
    except (OSError, KeyError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps({"archive": str(target), **receipt}, indent=2))


if __name__ == "__main__":
    main()
