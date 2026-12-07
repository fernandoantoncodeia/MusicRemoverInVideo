"""A stand-in for the demucs CLI: 'separates' by copying the input as the vocals stem.

Environment switches: FAKE_DEMUCS_FAIL=1 exits non-zero; FAKE_DEMUCS_LOG=<file> appends one line per call;
FAKE_DEMUCS_NOTCH_HZ=<hz> removes that tone (+/-150 Hz) from the vocals, like Demucs removes a timer beep.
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
if os.environ.get("FAKE_DEMUCS_NOTCH_HZ"):
    import wave

    import numpy as np

    hz = float(os.environ["FAKE_DEMUCS_NOTCH_HZ"])
    with wave.open(str(out / "vocals.wav"), "rb") as w:
        params, raw = w.getparams(), w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype="<i2").reshape(-1, params.nchannels).astype(np.float64)
    spec = np.fft.rfft(x, axis=0)
    spec[np.abs(np.fft.rfftfreq(len(x), 1 / params.framerate) - hz) <= 150] = 0
    y = np.clip(np.rint(np.fft.irfft(spec, n=len(x), axis=0)), -32768, 32767).astype("<i2")
    with wave.open(str(out / "vocals.wav"), "wb") as w:
        w.setparams(params)
        w.writeframes(y.tobytes())
shutil.copyfile(args.input, out / "no_vocals.wav")
