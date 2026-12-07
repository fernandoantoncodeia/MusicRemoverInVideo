"""One bad file name or one unexpected error must never stop a batch."""

import io
from pathlib import Path

from vocals_only import cli
from vocals_only.discovery import Job, find_videos
from vocals_only.pipeline import Options


def test_say_survives_a_console_that_cannot_encode(monkeypatch):
    raw = io.BytesIO()
    cp1252 = io.TextIOWrapper(raw, encoding="cp1252", errors="strict")
    monkeypatch.setattr(cli.sys, "stdout", cp1252)
    cli._configure_streams()
    cli._say("[1/2] 40_Fire Up \U0001f525 Your Abs.mp4")
    cp1252.flush()
    assert b"\\U0001f525" in raw.getvalue()


def test_say_survives_even_without_reconfigure(monkeypatch):
    raw = io.BytesIO()
    cp1252 = io.TextIOWrapper(raw, encoding="cp1252", errors="strict")
    monkeypatch.setattr(cli.sys, "stdout", cp1252)
    cli._say("\U0001f525")  # no _configure_streams: the fallback inside _say must cope
    cp1252.flush()
    assert b"\\U0001f525" in raw.getvalue()


def test_unexpected_error_fails_one_file_only(monkeypatch, tmp_path, capsys):
    jobs = [Job(tmp_path / n, tmp_path / (Path(n).stem + "-vocals.mp4")) for n in ("a.mp4", "b.mp4", "c.mp4")]

    def fake(source, output, tools, opts, log, warnings):
        if source.name == "b.mp4":
            raise RuntimeError("boom")
        return "done"

    monkeypatch.setattr(cli, "process_file", fake)
    done, skipped, failures = cli._run_jobs(jobs, None, Options(), [])
    assert (done, skipped, len(failures)) == (2, 0, 1)
    assert "boom" in failures[0][1]


def test_find_videos_skips_unreadable_entries_and_non_videos(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "a.mp4").write_bytes(b"x")
    (tmp_path / "sub" / "\U0001f525 b.MKV").write_bytes(b"x")
    (tmp_path / "plan.pdf").write_bytes(b"x")
    (tmp_path / "a-vocals.mp4").write_bytes(b"x")
    flat = [p.name for p in find_videos(tmp_path, False)]
    deep = [p.name for p in find_videos(tmp_path, True)]
    assert flat == ["a.mp4"]
    assert deep == ["a.mp4", "\U0001f525 b.MKV"]
