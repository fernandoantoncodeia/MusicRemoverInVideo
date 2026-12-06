"""Check the architecture documents and the per-change gate records.

    python scripts/check_architecture_docs.py [--change NAME] [--stage design-alignment|post-apply]

Rules (see AGENTS.md, "Architecture Docs Gate"):
- the four documents exist under architecture/;
- each reference has exactly one mermaid diagram and no dated decision entries (### YYYY-MM-DD);
- each history has at least one dated entry, all entries dated and in chronological order;
- each change with an architecture-gate.md has, per recorded stage, an `outcome:` of passed, or waived with a reason,
  and at least one history entry listed; with --change/--stage that stage must be recorded and passed or waived.
Exit status 0 when everything holds.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent
ARCH = ROOT / "architecture"
REFERENCES = ["functional-architecture.md", "technical-architecture.md"]
HISTORIES = ["functional-architecture-history.md", "technical-architecture-history.md"]
DATED = re.compile(r"^### (\d{4}-\d{2}-\d{2}) — .+$", re.M)
STAGES = ("design-alignment", "post-apply")


def check_documents() -> List[str]:
    problems = []
    for name in REFERENCES + HISTORIES:
        if not (ARCH / name).is_file():
            problems.append(f"missing architecture/{name}")
    for name in REFERENCES:
        path = ARCH / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if text.count("```mermaid") != 1:
            problems.append(f"{name}: needs exactly one mermaid diagram, found {text.count('```mermaid')}")
        if DATED.search(text):
            problems.append(f"{name}: a reference must not hold dated decision entries (they belong in the history)")
    for name in HISTORIES:
        path = ARCH / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        dates = DATED.findall(text)
        if not dates:
            problems.append(f"{name}: no dated entries")
        if dates != sorted(dates):
            problems.append(f"{name}: entries are not in chronological order (history is append-only)")
        stray = [l for l in text.splitlines() if l.startswith("### ") and not DATED.match(l)]
        if stray:
            problems.append(f"{name}: undated entry heading: {stray[0]}")
    return problems


def check_gate(change: Path, required_stage: str | None) -> List[str]:
    record = change / "architecture-gate.md"
    if not record.is_file():
        return [f"{change.name}: no architecture-gate.md"] if required_stage else []
    problems, text = [], record.read_text(encoding="utf-8")
    sections = re.split(r"^## stage: ", text, flags=re.M)[1:]
    seen = {}
    for section in sections:
        stage = section.splitlines()[0].strip()
        seen[stage] = section
        outcome = re.search(r"^outcome: (\S+)(.*)$", section, re.M)
        if stage not in STAGES:
            problems.append(f"{change.name}: unknown stage '{stage}'")
        if not outcome or outcome.group(1) not in ("passed", "waived"):
            problems.append(f"{change.name}/{stage}: outcome must be passed or waived")
        elif outcome.group(1) == "waived" and not outcome.group(2).strip(" :-"):
            problems.append(f"{change.name}/{stage}: a waiver needs a recorded reason")
        if not re.search(r"^- history: .+", section, re.M):
            problems.append(f"{change.name}/{stage}: lists no history entry")
        if not re.search(r"^  interpretation: .+", section, re.M):
            problems.append(f"{change.name}/{stage}: lists no interpretation")
    if required_stage and required_stage not in seen:
        problems.append(f"{change.name}: stage '{required_stage}' is not recorded")
    return problems


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--change")
    p.add_argument("--stage", choices=STAGES)
    args = p.parse_args()
    problems = check_documents()
    changes = ROOT / "openspec" / "changes"
    targets = [changes / args.change] if args.change else [c for c in changes.iterdir() if c.is_dir() and c.name != "archive"]
    for change in targets:
        problems += check_gate(change, args.stage if args.change else None)
    for problem in problems:
        print(f"FAIL {problem}")
    print("architecture documents: " + ("OK" if not problems else f"{len(problems)} problem(s)"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
