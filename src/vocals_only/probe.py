"""Reading a media file's streams with ffprobe."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .errors import ProcessingError
from .tools import run

#: Stream tags worth carrying over to the rewritten audio stream.
KEPT_TAGS = ("language", "title", "handler_name")


@dataclass
class AudioStream:
    position: int  # index among the audio streams (what ffmpeg calls 0:a:<position>)
    index: int  # absolute stream index in the container
    codec: str
    sample_rate: int
    channels: int
    start_time: float  # seconds, relative to the container timeline
    duration: Optional[float]  # seconds, None when the container does not say
    tags: Dict[str, str] = field(default_factory=dict)
    default: bool = False


@dataclass
class MediaInfo:
    audio: List[AudioStream]
    has_video: bool
    has_subtitles: bool
    format_duration: Optional[float]
    start_time: float = 0.0  # container start (seconds); ffmpeg shifts every input so this becomes 0


def _float(value) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


_DURATION_TAG = re.compile(r"^(\d+):(\d+):(\d+(?:\.\d+)?)$")


def _duration_from_tags(tags: Dict[str, str]) -> Optional[float]:
    for key, value in tags.items():
        if key.upper() == "DURATION":
            match = _DURATION_TAG.match(value.strip())
            if match:
                h, m, s = match.groups()
                return int(h) * 3600 + int(m) * 60 + float(s)
    return None


def parse_probe(data: dict) -> MediaInfo:
    """Turn ffprobe's JSON into a MediaInfo (pure, so it can be tested without ffprobe)."""
    audio: List[AudioStream] = []
    has_video = False
    has_subtitles = False
    for stream in data.get("streams", []):
        kind = stream.get("codec_type")
        if kind == "video" and not stream.get("disposition", {}).get("attached_pic"):
            has_video = True
        elif kind == "subtitle":
            has_subtitles = True
        elif kind == "audio":
            tags = {k.lower(): v for k, v in (stream.get("tags") or {}).items()}
            duration = _float(stream.get("duration"))
            if duration is None:
                duration = _duration_from_tags(stream.get("tags") or {})
            audio.append(
                AudioStream(
                    position=len(audio),
                    index=int(stream.get("index", 0)),
                    codec=str(stream.get("codec_name", "")),
                    sample_rate=int(_float(stream.get("sample_rate")) or 0),
                    channels=int(stream.get("channels") or 0),
                    start_time=_float(stream.get("start_time")) or 0.0,
                    duration=duration,
                    tags={k: v for k, v in tags.items() if k in KEPT_TAGS},
                    default=bool(stream.get("disposition", {}).get("default")),
                )
            )
    return MediaInfo(
        audio=audio,
        has_video=has_video,
        has_subtitles=has_subtitles,
        format_duration=_float((data.get("format") or {}).get("duration")),
        start_time=_float((data.get("format") or {}).get("start_time")) or 0.0,
    )


def probe(ffprobe: str, path: Path) -> MediaInfo:
    proc = run(
        [ffprobe, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
        timeout=300,
        what=f"ffprobe on {path.name}",
    )
    try:
        return parse_probe(json.loads(proc.stdout))
    except (ValueError, KeyError) as exc:
        raise ProcessingError(f"ffprobe returned unreadable output for {path.name}: {exc}") from exc
