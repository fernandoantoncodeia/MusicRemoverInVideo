"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from . import __version__
from .discovery import Job, plan_jobs
from .errors import OutputConflict, ProcessingError, UsageError, VocalsOnlyError
from .pipeline import Options, process_file
from .tools import Tools, check_dependencies

EXIT_OK, EXIT_FAILED, EXIT_USAGE = 0, 1, 2


DESCRIPTION = """\
Remove the music from videos and keep only the voices, in perfect sync with the picture.

For every video it is given, vocals-only separates the audio into vocals and everything else with the Demucs
neural network, throws the "everything else" away, and writes a new video that has the original picture
(copied, never re-encoded) and only the vocals as sound. Typical use: take a training video with annoying
background music, so you can play your own music and still hear the instructions.

PATH is a video file, or a folder. The result is named <name>-vocals<ext> (lesson.mp4 -> lesson-vocals.mp4) and
is written next to the original unless you choose another place. Original files are never modified.
"""

EPILOG = """\
examples:
  vocals-only lesson.mp4                        one file -> lesson-vocals.mp4 next to it
  vocals-only D:\\Training                      every video directly inside the folder
  vocals-only D:\\Training -r                   ... and inside all its subfolders
  vocals-only D:\\Training -r -o D:\\Clean        results under D:\\Clean, same folder layout, names get -vocals
  vocals-only lesson.mp4 --output-file D:\\Clean\\lesson.mp4     choose the exact output path (one file only)
  vocals-only D:\\Training -r --dry-run         only list what would be done

video files are recognised by extension: mp4 mkv mov avi webm m4v wmv flv ts (any letter case).
Files that end in -vocals (this tool's own results) are never processed again.

exit status:
  0  every selected file was processed or deliberately skipped (already done, or no audio)
  1  at least one file failed (the others were still processed; failures are listed at the end)
  2  bad command line, path not found, or a missing dependency (nothing was processed)
  130  interrupted with Ctrl-C (temporary files are removed, originals untouched)

environment:
  VOCALS_ONLY_FFMPEG, VOCALS_ONLY_FFPROBE   full path of ffmpeg / ffprobe when they are not on PATH
  TEMP / TMPDIR                              where temporary files go (about 5x the audio, as 16-bit stereo WAV)

dependencies: Python 3.10+, ffmpeg and ffprobe, and Demucs (pip install ".[separation]" from the checkout).
more: README.md, INSTALL.md (including GPU setup) and USAGE.md.
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="vocals-only",
        usage="vocals-only [options] PATH",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "path", metavar="PATH", type=Path,
        help="a video file, or a folder of videos (only the videos directly inside it, unless -r is given)",
    )
    sel = p.add_argument_group("choosing files")
    sel.add_argument(
        "-r", "--recursive", action="store_true",
        help="when PATH is a folder, also process every video in all of its subfolders",
    )
    out = p.add_argument_group("choosing where results go (default: next to each original, as <name>-vocals<ext>)")
    out.add_argument(
        "-o", "--output-dir", metavar="DIR", type=Path,
        help="write results under DIR instead of beside the originals. Names still get -vocals; with a folder "
        "as PATH the subfolder layout is reproduced under DIR. DIR is created if needed",
    )
    out.add_argument(
        "--output-file", metavar="FILE", type=Path,
        help="write the result to exactly this path (no -vocals added; its extension picks the container). "
        "Only valid when PATH is a single file. Takes priority over --output-dir",
    )
    out.add_argument(
        "--overwrite", action="store_true",
        help="replace result files that already exist (default: skip them, so an interrupted batch can be re-run)",
    )
    out.add_argument(
        "--dry-run", action="store_true",
        help="print which files would be processed and where the results would go, then stop; "
        "nothing is written and no dependency is needed",
    )
    sep = p.add_argument_group("separation engine")
    sep.add_argument(
        "--model", default="htdemucs", metavar="NAME",
        help="Demucs model that does the separation (default: htdemucs). Other Demucs models also work, "
        "e.g. htdemucs_ft: slower, slightly cleaner. Downloaded on first use",
    )
    sep.add_argument(
        "--device", default="auto", choices=["auto", "cpu", "cuda", "mps"],
        help="where to compute: auto (default) uses an NVIDIA GPU (cuda) if PyTorch can, else an Apple GPU (mps), "
        "else the CPU. A GPU is typically 10-20x faster than a CPU",
    )
    sep.add_argument(
        "--segment-minutes", type=float, default=30.0, metavar="N",
        help="audio longer than N minutes (default: 30) is separated in equal pieces of at most N minutes, "
        "then joined without gaps or shifts, to bound memory use. Lower it if you run out of memory",
    )
    sep.add_argument(
        "--demucs-cmd", metavar="CMD",
        help="how to start Demucs when it is not found automatically, e.g. "
        "\"C:\\tools\\venv\\Scripts\\demucs.exe\" (default: 'demucs' on PATH, else python -m demucs)",
    )
    p.add_argument("-V", "--version", action="version", version=f"vocals-only {__version__}")
    return p


def _say(message: str) -> None:
    print(message, flush=True)


def _run_jobs(jobs: List[Job], tools: Tools, opts: Options) -> Tuple[int, int, List[Tuple[Job, str]]]:
    done = skipped = 0
    failures: List[Tuple[Job, str]] = []
    for n, job in enumerate(jobs, 1):
        prefix = f"[{n}/{len(jobs)}] {job.source.name}"
        _say(prefix)
        try:
            status = process_file(job.source, job.output, tools, opts, lambda m: _say(f"    {m}"))
        except ProcessingError as exc:
            _say(f"    FAILED: {exc}")
            failures.append((job, str(exc)))
            continue
        except Exception as exc:  # one unexpected error must not stop the rest of the batch
            _say(f"    FAILED: unexpected error: {exc!r}")
            failures.append((job, f"unexpected error: {exc!r}"))
            continue
        if status == "done":
            done += 1
            _say(f"    done -> {job.output}")
        else:
            skipped += 1
    return done, skipped, failures


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.segment_minutes <= 0:
            raise UsageError("--segment-minutes must be positive")
        jobs = plan_jobs(args.path, args.recursive, args.output_dir, args.output_file)
    except OutputConflict as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except VocalsOnlyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if not jobs:
        _say("No video files found.")
        return EXIT_OK
    if args.dry_run:
        for job in jobs:
            note = "  (exists, would be skipped)" if job.output.exists() and not args.overwrite else ""
            _say(f"{job.source} -> {job.output}{note}")
        _say(f"{len(jobs)} file(s) would be processed.")
        return EXIT_OK

    try:
        tools = check_dependencies(args.demucs_cmd, args.device)
    except VocalsOnlyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    _say(f"Demucs {tools.demucs.version or '(version unknown)'}, model {args.model}, device {tools.device}")
    for note in tools.notes:
        _say(f"note: {note}")

    opts = Options(model=args.model, segment_minutes=args.segment_minutes, overwrite=args.overwrite)
    try:
        done, skipped, failures = _run_jobs(jobs, tools, opts)
    except KeyboardInterrupt:
        print("\ninterrupted; temporary files removed, originals untouched", file=sys.stderr)
        return 130

    _say(f"\nProcessed {done}, skipped {skipped}, failed {len(failures)} of {len(jobs)} file(s).")
    for job, reason in failures:
        _say(f"  FAILED {job.source}: {reason}")
    return EXIT_FAILED if failures else EXIT_OK
