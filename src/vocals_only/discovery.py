"""Choosing which files to process, and where each result goes."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .errors import OutputConflict, UsageError

VIDEO_EXTENSIONS = frozenset(
    {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".wmv", ".flv", ".ts"}
)
SUFFIX = "-vocals"
BEEPS_SUFFIX = "-beeps"


def is_output_name(path: Path) -> bool:
    """True for a file this tool produced (or is still producing): ``x-vocals.mp4``, ``x-vocals.partial.mp4``."""
    stem = path.stem.lower()
    if stem.endswith(".partial"):
        stem = stem[: -len(".partial")]
    return stem.endswith(SUFFIX) or stem.endswith(BEEPS_SUFFIX)


def is_video(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTENSIONS and not is_output_name(path)


def _inside(path: Path, folder: Path) -> bool:
    try:
        path.resolve().relative_to(folder.resolve())
        return True
    except ValueError:
        return False


@dataclass(frozen=True)
class Job:
    source: Path
    output: Path


def find_videos(root: Path, recursive: bool, exclude_dir: Optional[Path] = None) -> List[Path]:
    """Video files in ``root`` (and its subfolders when recursive), in a stable order."""
    found: List[Path] = []
    # os.walk skips folders it cannot read (onerror ignored) instead of aborting the whole listing
    for folder, dirs, files in os.walk(root):
        if not recursive:
            dirs[:] = []
        for name in files:
            p = Path(folder) / name
            try:
                ok = is_video(p) and not (exclude_dir is not None and _inside(p, exclude_dir))
            except OSError:
                ok = False
            if ok:
                found.append(p)
    return sorted(found, key=lambda p: [part.lower() for part in p.relative_to(root).parts])


def derive_output(
    source: Path,
    root: Optional[Path],
    output_dir: Optional[Path],
    output_file: Optional[Path],
    suffix: str = SUFFIX,
) -> Path:
    """Where the result for ``source`` goes. Pure: dry-run and the real run both use it.

    ``root`` is the folder the user passed (None for a single file). Precedence: ``output_file``; else
    ``<name><suffix><ext>`` under ``output_dir`` keeping the relative subfolders; else beside the source.
    Raises OutputConflict when the result would be the original file.
    """
    if output_file is not None:
        target = output_file
    else:
        name = source.stem + suffix + source.suffix
        if output_dir is not None:
            relative = source.parent.relative_to(root) if root is not None else Path()
            target = output_dir / relative / name
        else:
            target = source.parent / name
    if _same_path(target, source):
        raise OutputConflict(f"the output path is the original file itself: {source}")
    return target


def _same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b)) or (
        a.exists() and b.exists() and os.path.samefile(a, b)
    )


def plan_jobs(
    path: Path,
    recursive: bool,
    output_dir: Optional[Path],
    output_file: Optional[Path],
    suffix: str = SUFFIX,
) -> List[Job]:
    """Resolve the command-line path into a list of source/output pairs."""
    if not path.exists():
        raise UsageError(f"path does not exist: {path}")
    if path.is_file():
        if path.suffix.lower() not in VIDEO_EXTENSIONS:
            raise UsageError(f"not a recognized video file: {path.name}")
        if output_file is not None and not output_file.suffix:
            raise UsageError("--output-file needs a file name with an extension, such as clean.mp4")
        return [Job(path, derive_output(path, None, output_dir, output_file, suffix))]
    if output_file is not None:
        raise UsageError("--output-file needs a single input file, not a folder; use --output-dir instead")
    sources = find_videos(path, recursive, exclude_dir=output_dir)
    return [Job(src, derive_output(src, path, output_dir, None, suffix)) for src in sources]
