"""Which audio codec to encode the vocals with, per output container."""

from __future__ import annotations

from typing import List

#: extension -> (ffmpeg audio encoder, bitrate)
_TABLE = {
    ".mp4": ("aac", "192k"),
    ".m4v": ("aac", "192k"),
    ".mov": ("aac", "192k"),
    ".mkv": ("aac", "192k"),
    ".ts": ("aac", "192k"),
    ".flv": ("aac", "192k"),
    ".webm": ("libopus", "160k"),
    ".avi": ("libmp3lame", "192k"),
    ".wmv": ("wmav2", "192k"),
}
_FALLBACK = ("aac", "192k")


def audio_encoder(extension: str) -> List[str]:
    """ffmpeg arguments selecting the audio encoder for an output container (AAC when unsure)."""
    codec, bitrate = _TABLE.get(extension.lower(), _FALLBACK)
    return ["-c:a", codec, "-b:a", bitrate]


def faststart_args(extension: str) -> List[str]:
    return ["-movflags", "+faststart"] if extension.lower() in (".mp4", ".m4v", ".mov") else []


#: Samples the encoder puts before the audio that a decoder only skips when the container says so. MP3 in AVI
#: carries no such header, so the audio would play this much late (libmp3lame: 576 encoder + 529 decoder delay).
_UNSIGNALLED_DELAY = {".avi": 1105}


def unsignalled_delay(extension: str) -> int:
    """Samples of encoder delay the container cannot tell a decoder to skip (0 when it can)."""
    return _UNSIGNALLED_DELAY.get(extension.lower(), 0)
