"""A stand-in for the demucs CLI: 'separates' by copying the input as the vocals stem.

Environment switches: FAKE_DEMUCS_FAIL=1 exits non-zero; FAKE_DEMUCS_LOG=<file> appends one line per call.
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

parser = argparse.ArgumentParser(prog="fake_demucs")
parser.add_argument("-n")
parser.add_argument("-d")
parser.add_argument("-o")
parser.add_argument("--two-stems")
parser.add_argument("input", nargs="?")
args = parser.parse_args()

if os.environ.get("FAKE_DEMUCS_LOG") and args.input:
    with open(os.environ["FAKE_DEMUCS_LOG"], "a", encoding="utf-8") as log:
        log.write(f"{args.n} {args.d} {args.two_stems} {Path(args.input).name}\n")
if os.environ.get("FAKE_DEMUCS_FAIL"):
    print("fake demucs: simulated failure", file=sys.stderr)
    sys.exit(3)
if args.input is None:
    sys.exit(0)  # --help style self-check
out = Path(args.o) / args.n / Path(args.input).stem
out.mkdir(parents=True, exist_ok=True)
shutil.copyfile(args.input, out / "vocals.wav")
shutil.copyfile(args.input, out / "no_vocals.wav")
