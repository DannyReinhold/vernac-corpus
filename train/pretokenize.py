#!/usr/bin/env python3
"""Model-neutral CLI for tokenizing the same, already assembled chat split."""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path, help="Assembled chat directory containing mix.json")
    parser.add_argument("--dataset-dir", required=True, type=Path)
    parser.add_argument("--max-len", type=int, default=8192)
    args = parser.parse_args()
    compat = args.model_dir / "tokenizer-compat"
    tokenizer = compat if compat.is_dir() else args.model_dir
    implementation = Path(__file__).resolve().parents[1] / "training/pretokenize.py"
    subprocess.run([sys.executable, str(implementation), "--input", str(args.input),
                    "--out", str(args.dataset_dir), "--tokenizer", str(tokenizer),
                    "--seq-limit", str(args.max_len)], check=True)


if __name__ == "__main__":
    main()
