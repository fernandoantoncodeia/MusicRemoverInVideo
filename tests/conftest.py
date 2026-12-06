import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vocals_only.probe import parse_probe  # noqa: E402
from vocals_only.tools import DemucsCommand, Tools  # noqa: E402

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
FAKE = Path(__file__).parent / "fixtures" / "fake_demucs.py"


def pytest_collection_modifyitems(items):
    if HAVE_FFMPEG:
        return
    skip = pytest.mark.skip(reason="ffmpeg/ffprobe not on PATH")
    for item in items:
        if "ffmpeg" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def tools():
    return Tools(
        ffmpeg=shutil.which("ffmpeg") or "ffmpeg",
        ffprobe=shutil.which("ffprobe") or "ffprobe",
        demucs=DemucsCommand(argv=[sys.executable, str(FAKE)], version="fake"),
        device="cpu",
    )


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def make_video(path: Path, duration=6.0, audio_offset=0.0, burst=(3.0, 3.5), audio_streams=1, with_audio=True,
               rate=44100, channels=2, size="160x120"):
    """A small video whose audio is silence with a 440 Hz burst at a known time (start offset optional)."""
    cmd = ["-f", "lavfi", "-i", f"testsrc=duration={duration}:size={size}:rate=25"]
    n = audio_streams if with_audio else 0
    for i in range(n):
        if audio_offset:
            cmd += ["-itsoffset", audio_offset]
        a, b = burst[0] + i, burst[1] + i
        cmd += ["-f", "lavfi", "-i", f"aevalsrc='sin(2*PI*{440 + 110 * i}*t)*between(t,{a},{b})':s={rate}:d={duration}"]
    cmd += ["-map", "0:v"]
    for i in range(n):
        cmd += ["-map", f"{i + 1}:a"]
    cmd += ["-c:v", "mpeg4", "-q:v", "5"]
    if n:
        cmd += ["-c:a", "aac", "-ac", channels, "-ar", rate]
        for i in range(n):
            cmd += [f"-metadata:s:a:{i}", f"language={'eng' if i == 0 else 'spa'}"]
    cmd += [path]
    ffmpeg(*cmd)
    return path


def probe_file(path: Path):
    import json
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout
    return parse_probe(json.loads(out))


def onset_seconds(path: Path, audio_position=0, threshold=2000):
    """Absolute time (container timeline) of the first loud sample of an audio stream: stream start + decoded position."""
    import array
    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", f"0:a:{audio_position}", "-ac", "1",
         "-ar", "44100", "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout
    samples = array.array("h")
    samples.frombytes(raw[: len(raw) // 2 * 2])
    for i, s in enumerate(samples):
        if abs(s) > threshold:
            return probe_file(path).audio[audio_position].start_time + i / 44100
    return None


def video_md5(path: Path):
    out = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:v", "-c", "copy", "-f", "md5", "-"],
        check=True, capture_output=True, text=True,
    ).stdout
    return out.strip()
