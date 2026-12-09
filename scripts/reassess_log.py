"""Re-assess, with the current beep criteria, every video a past run reported as "possible timer beeps ... not kept".

Detection only (ffmpeg + numpy, no Demucs, no output written): it extracts each source's audio, runs the same
assessment the tool runs, and reports which videos would now be kept. Feed the printed list to the tool with
--overwrite to redo just those.

Usage:
    python scripts/reassess_log.py allsports.log [--report out.tsv] [--redo redo.txt] [--only SUBSTRING]

The log must come from the tool (lines "[i/N] name", "audio stream k: possible timer beeps (...)", "done -> ...").
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from vocals_only import beeps  # noqa: E402

HEAD = re.compile(r"^\[(\d+)/\d+\] (.*)$")
WEAK = re.compile(r"audio stream (\d+): possible timer beeps \((\d+) at (\d+) Hz\), not kept")
DONE = re.compile(r"done -> (.*)-vocals(\.[^.\/]+)$")


def parse(log: Path) -> List[Tuple[Path, Dict[int, str]]]:
    """(source path, {stream number: old verdict text}) for every file with a not-kept warning."""
    found: List[Tuple[Path, Dict[int, str]]] = []
    name, old = None, {}
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        m = HEAD.match(line)
        if m:
            name, old = m.group(2).strip(), {}
            continue
        m = WEAK.search(line)
        if m and name:
            old[int(m.group(1))] = f"weak {m.group(2)}@{m.group(3)}"
        m = DONE.search(line)
        if m and name and old:
            found.append((Path(m.group(1)).parent / name, old))
    return found


def probe_streams(source: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "csv=p=0", str(source)], capture_output=True, text=True)
    return len([x for x in out.stdout.split() if x.strip()])


def assess_stream(source: Path, position: int, tmp: Path) -> beeps.Assessment:
    wav = tmp / "a.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-map", f"0:a:{position}", "-ac", "2",
                    "-ar", "44100", "-c:a", "pcm_s16le", str(wav)], check=True)
    try:
        return beeps.assess_wav(wav)
    finally:
        wav.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", type=Path)
    ap.add_argument("--report", type=Path, default=Path("reassess-report.tsv"))
    ap.add_argument("--redo", type=Path, default=Path("reassess-redo.txt"))
    ap.add_argument("--only", default="", help="only sources whose path contains this text")
    args = ap.parse_args()
    items = [(p, o) for p, o in parse(args.log) if args.only.lower() in str(p).lower()]
    redo: List[Path] = []
    with open(args.report, "w", encoding="utf-8") as rep, tempfile.TemporaryDirectory() as td:
        rep.write("source\tstream\told\tnew\tvotes\tcount\tpitch_hz\n")
        for i, (source, old) in enumerate(items, 1):
            line = f"[{i}/{len(items)}] {source.name}"
            if not source.exists():
                print(line.encode("ascii", "replace").decode(), "-> source missing", flush=True)
                continue
            for stream, was in sorted(old.items()):
                try:
                    a = assess_stream(source, stream - 1, Path(td))
                except Exception as exc:  # noqa: BLE001 - one bad file must not stop the sweep
                    print(f"{line} stream {stream}: error {exc}".encode("ascii", "replace").decode(), flush=True)
                    continue
                rep.write(f"{source}\t{stream}\t{was}\t{a.verdict}\t{a.votes}\t{a.count}\t{a.pitch:.0f}\n")
                rep.flush()
                tag = f"{was} -> {a.verdict} ({a.votes} votes, {a.count} at {a.pitch:.0f} Hz)"
                print(f"{line} stream {stream}: {tag}".encode("ascii", "replace").decode(), flush=True)
                if a.verdict == beeps.CLEAR and source not in redo:
                    redo.append(source)
    args.redo.write_text("\n".join(str(p) for p in redo) + ("\n" if redo else ""), encoding="utf-8")
    print(f"\n{len(redo)} of {len(items)} videos would now keep their beeps: list in {args.redo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
