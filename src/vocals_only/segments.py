"""Cutting long audio into segments for separation and joining the results back sample-exactly."""

from __future__ import annotations

import math
import shutil
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import List

#: Audio is separated at this rate/layout (what Demucs works in), always 16-bit PCM.
RATE = 44100
CHANNELS = 2
SAMPLE_WIDTH = 2
OVERLAP_SECONDS = 2.0
_CHUNK_FRAMES = 1 << 18


@dataclass(frozen=True)
class Segment:
    core_start: int  # first sample this segment is responsible for
    core_end: int  # one past the last
    in_start: int  # first sample fed to the separator (core plus overlap)
    in_end: int


def plan_segments(total: int, limit: int, overlap: int = int(OVERLAP_SECONDS * RATE)) -> List[Segment]:
    """N = ceil(total / limit) cores of near-equal length that tile [0, total) exactly, each padded with overlap.

    The cores never overlap and leave no gap, so joining them cannot shift anything.
    """
    if total <= 0:
        return [Segment(0, 0, 0, 0)]
    if total <= limit:
        return [Segment(0, total, 0, total)]
    count = math.ceil(total / limit)
    segments = []
    for i in range(count):
        a = i * total // count
        b = (i + 1) * total // count
        segments.append(Segment(a, b, max(0, a - overlap), min(total, b + overlap)))
    return segments


def wav_frames(path: Path) -> int:
    with wave.open(str(path), "rb") as src:
        return src.getnframes()


def cut_wav(src_path: Path, dst_path: Path, start: int, end: int) -> None:
    """Copy frames [start, end) of a PCM WAV; frames beyond the end of the source are written as silence."""
    with wave.open(str(src_path), "rb") as src, wave.open(str(dst_path), "wb") as dst:
        dst.setparams(src.getparams())
        frame_bytes = src.getsampwidth() * src.getnchannels()
        available = src.getnframes()
        src.setpos(min(start, available))
        remaining = end - start
        while remaining > 0:
            chunk = src.readframes(min(_CHUNK_FRAMES, remaining))
            if not chunk:
                dst.writeframes(b"\x00" * frame_bytes * remaining)
                break
            dst.writeframes(chunk)
            remaining -= len(chunk) // frame_bytes


def join_wavs(parts: List[Path], dst_path: Path) -> None:
    """Concatenate PCM WAVs of identical format without gaps or overlaps."""
    if len(parts) == 1:
        shutil.copyfile(parts[0], dst_path)
        return
    with wave.open(str(parts[0]), "rb") as first:
        params = first.getparams()
    with wave.open(str(dst_path), "wb") as dst:
        dst.setparams(params)
        for part in parts:
            with wave.open(str(part), "rb") as src:
                while True:
                    chunk = src.readframes(_CHUNK_FRAMES)
                    if not chunk:
                        break
                    dst.writeframes(chunk)
