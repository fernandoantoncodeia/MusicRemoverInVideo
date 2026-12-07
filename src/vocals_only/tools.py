"""Locating ffmpeg, ffprobe and Demucs, picking a device, and running subprocesses."""

from __future__ import annotations

import importlib.util
import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence

from .errors import DependencyError, ProcessingError

FFMPEG_ENV = "VOCALS_ONLY_FFMPEG"
FFPROBE_ENV = "VOCALS_ONLY_FFPROBE"

_INSTALL_HINTS = {
    "win32": "install it with: winget install Gyan.FFmpeg (then open a new terminal)",
    "darwin": "install it with: brew install ffmpeg",
}
_DEFAULT_HINT = "install ffmpeg from your package manager or https://ffmpeg.org/download.html"


def utf8_env() -> dict:
    """Environment for child processes: Python children read and write UTF-8 whatever the console code page."""
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _find_tool(name: str, env_var: str) -> str:
    override = os.environ.get(env_var)
    if override:
        if Path(override).is_file() or shutil.which(override):
            return override
        raise DependencyError(f"{env_var} points to '{override}', which does not exist")
    found = shutil.which(name)
    if found:
        return found
    hint = _INSTALL_HINTS.get(sys.platform, _DEFAULT_HINT)
    raise DependencyError(f"{name} not found on PATH (or set {env_var}); {hint}")


def ffmpeg_executable() -> str:
    return _find_tool("ffmpeg", FFMPEG_ENV)


def ffprobe_executable() -> str:
    return _find_tool("ffprobe", FFPROBE_ENV)


@dataclass
class DemucsCommand:
    argv: List[str]
    version: Optional[str] = None


def resolve_demucs(explicit: Optional[str] = None) -> DemucsCommand:
    """Find a way to run Demucs: ``--demucs-cmd``, the ``demucs`` script on PATH, or ``python -m demucs``."""
    if explicit:
        argv = shlex.split(explicit, posix=(os.name != "nt"))
        if not argv:
            raise DependencyError("--demucs-cmd is empty")
    elif shutil.which("demucs"):
        argv = [shutil.which("demucs")]
    elif importlib.util.find_spec("demucs") is not None:
        argv = [sys.executable, "-m", "demucs"]
    else:
        raise DependencyError(
            "Demucs not found; install it with: pip install demucs numpy (or pip install '.[separation]' from the "
            "vocals-only checkout), or use --demucs-cmd"
        )
    try:
        probe = subprocess.run(
            [*argv, "--help"], capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=utf8_env(), timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise DependencyError(f"cannot run Demucs ({' '.join(argv)}): {exc}") from exc
    if probe.returncode != 0:
        tail = (probe.stderr or probe.stdout).strip().splitlines()[-3:]
        raise DependencyError(f"Demucs ({' '.join(argv)}) failed its self-check: {' | '.join(tail)}")
    return DemucsCommand(argv=argv, version=_demucs_version(argv))


def _python_beside(argv: Sequence[str]) -> Optional[str]:
    """The Python interpreter that Demucs runs under (the one beside its launcher, or ours for ``-m demucs``)."""
    if len(argv) >= 3 and argv[1:3] == ["-m", "demucs"]:
        return argv[0]
    exe = shutil.which(argv[0]) or argv[0]
    folder = Path(exe).resolve().parent
    for name in ("python.exe", "python3", "python"):
        candidate = folder / name
        if candidate.is_file():
            return str(candidate)
    return None


def _demucs_version(argv: Sequence[str]) -> Optional[str]:
    python = _python_beside(argv)
    if not python:
        return None
    try:
        out = subprocess.run(
            [python, "-c", "import importlib.metadata as m; print(m.version('demucs'))"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_env(), timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None if out.returncode == 0 else None


def detect_device(demucs: DemucsCommand) -> str:
    """cuda, then Apple mps, else cpu, asked of the PyTorch that Demucs itself uses. Any failure means cpu."""
    python = _python_beside(demucs.argv)
    if not python:
        return "cpu"
    code = (
        "import torch\n"
        "print('cuda' if torch.cuda.is_available() else "
        "'mps' if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available() else 'cpu')"
    )
    try:
        out = subprocess.run(
            [python, "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=utf8_env(), timeout=180,
        )
    except (OSError, subprocess.SubprocessError):
        return "cpu"
    answer = out.stdout.strip().splitlines()[-1:] or ["cpu"]
    return answer[0] if out.returncode == 0 and answer[0] in ("cuda", "mps", "cpu") else "cpu"


@dataclass
class Tools:
    ffmpeg: str
    ffprobe: str
    demucs: Optional[DemucsCommand]
    device: str = "cpu"
    notes: List[str] = field(default_factory=list)


def check_dependencies(demucs_cmd: Optional[str], device: str, need_demucs: bool = True) -> Tools:
    """Verify every external dependency before any file is touched (no Demucs when nothing is separated)."""
    ffmpeg = ffmpeg_executable()
    ffprobe = ffprobe_executable()
    if not need_demucs:
        return Tools(ffmpeg=ffmpeg, ffprobe=ffprobe, demucs=None, device="cpu")
    demucs = resolve_demucs(demucs_cmd)
    chosen = detect_device(demucs) if device == "auto" else device
    notes: List[str] = []
    if chosen == "cpu" and device == "auto" and shutil.which("nvidia-smi"):
        notes.append(
            "an NVIDIA GPU is present but the PyTorch used by Demucs cannot use it, so the (much slower) CPU is used; "
            "see INSTALL.md, section 'Using the GPU'"
        )
    return Tools(ffmpeg=ffmpeg, ffprobe=ffprobe, demucs=demucs, device=chosen, notes=notes)


def run(cmd: Sequence[str], *, timeout: Optional[float] = None, what: str = "command") -> subprocess.CompletedProcess:
    """Run a child process capturing text output; raise ProcessingError with the stderr tail on failure."""
    try:
        proc = subprocess.run(
            list(cmd), capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=utf8_env(), timeout=timeout, stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as exc:
        raise ProcessingError(f"{what} timed out after {timeout:.0f}s") from exc
    except OSError as exc:
        raise ProcessingError(f"{what} could not start: {exc}") from exc
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or proc.stdout or "").strip().splitlines()[-8:])
        raise ProcessingError(f"{what} failed (exit {proc.returncode}): {tail}")
    return proc
