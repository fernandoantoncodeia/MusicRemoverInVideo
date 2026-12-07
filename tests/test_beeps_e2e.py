"""Beep keeping through the whole pipeline and the command line, with a Demucs stand-in that removes the beep tone."""
import subprocess

import numpy as np
import pytest

from conftest import ffmpeg, probe_file
from test_beeps import RATE, music, tone, write_wav
from vocals_only import beeps, cli
from vocals_only.pipeline import BeepWarning, Options, process_file

pytestmark = pytest.mark.ffmpeg

REGULAR = [5.0, 13.0, 21.0, 29.0, 37.0, 45.0]
ODD = [3.0, 14.3, 27.9, 41.1]


def beep_video(tmp_path, starts, name="timer.mp4", seconds=50):
    x = music(seconds)
    for s in starts:
        tone(x, s, 0.4)
    wav = write_wav(tmp_path / (name + ".wav"), x)
    out = tmp_path / name
    ffmpeg("-f", "lavfi", "-i", f"testsrc=duration={seconds}:size=160x120:rate=25", "-i", wav, "-map", "0:v", "-map", "1:a",
           "-c:v", "mpeg4", "-q:v", "5", "-c:a", "aac", "-b:a", "192k", "-shortest", out)
    return out


def beep_energy(path, start):
    """Share of the energy of [start, start+0.4] that sits within 150 Hz of 1 kHz, times the window's loudness."""
    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{start}", "-t", "0.4", "-i", str(path), "-map", "0:a:0", "-ac", "1",
         "-ar", str(RATE), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(float)
    spec = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), 1 / RATE)
    return float(spec[np.abs(freqs - 1000) <= 150].sum())


@pytest.fixture
def notch(monkeypatch):
    monkeypatch.setenv("FAKE_DEMUCS_NOTCH_HZ", "1000")


def run(tools, src, **kw):
    out = src.with_name(src.stem + "-vocals" + src.suffix)
    msgs, warnings = [], []
    process_file(src, out, tools, Options(**kw), msgs.append, warnings)
    return out, msgs, warnings


def test_clear_timer_is_kept_automatically(tools, tmp_path, notch):
    src = beep_video(tmp_path, REGULAR)
    out, msgs, warnings = run(tools, src)
    assert any("timer beeps detected" in m and "--no-keep-beeps" in m for m in msgs)
    assert any("kept 6 beeps" in m for m in msgs)
    assert warnings == []
    for s in REGULAR:
        assert beep_energy(out, s) > 0.2 * beep_energy(src, s)
    a, b = probe_file(src).audio[0], probe_file(out).audio[0]  # process_file already verified sync; double check
    assert abs((b.start_time + b.duration) - (a.start_time + a.duration)) < 0.05


def test_no_keep_beeps_gives_the_plain_result_and_runs_no_analysis(tools, tmp_path, notch, monkeypatch):
    src = beep_video(tmp_path, REGULAR)
    monkeypatch.setattr(beeps, "assess_wav", lambda *a: pytest.fail("analysis must not run"))
    out, msgs, warnings = run(tools, src, keep_beeps=False)
    assert not any("beep" in m for m in msgs) and warnings == []
    assert all(beep_energy(out, s) < 0.01 * beep_energy(src, s) for s in REGULAR)


def test_weak_signs_are_warned_not_kept(tools, tmp_path, notch):
    src = beep_video(tmp_path, ODD)
    out, msgs, warnings = run(tools, src)
    assert len(warnings) == 1 and warnings[0].count == 4 and abs(warnings[0].pitch - 1000) < 40
    assert warnings[0].source == src
    assert all(beep_energy(out, s) < 0.01 * beep_energy(src, s) for s in ODD)


def test_keep_beeps_forces_the_weak_ones_back_without_a_warning(tools, tmp_path, notch):
    src = beep_video(tmp_path, ODD)
    out, msgs, warnings = run(tools, src, keep_beeps=True)
    assert warnings == []
    assert all(beep_energy(out, s) > 0.2 * beep_energy(src, s) for s in ODD)


def test_forced_run_with_nothing_found_says_so(tools, tmp_path):
    src = beep_video(tmp_path, [])
    out, msgs, warnings = run(tools, src, keep_beeps=True)
    assert any("no timer beeps found" in m for m in msgs)


def test_music_only_video_is_untouched_by_auto_mode(tools, tmp_path):
    src = beep_video(tmp_path, [])
    _, msgs, warnings = run(tools, src)
    assert not any("beep" in m for m in msgs) and warnings == []


def run_cli(args, capsys):
    code = cli.main([str(a) for a in args])
    return code, capsys.readouterr()


def test_cli_warns_at_the_end_and_still_exits_zero(tools, tmp_path, notch, monkeypatch, capsys):
    src = beep_video(tmp_path, ODD)
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    code, cap = run_cli([src], capsys)
    assert code == 0
    tail = cap.out.split("Processed 1")[1]
    assert "possible timer beeps" in tail and str(src) in tail and "--keep-beeps" in tail


def test_cli_both_flags_is_a_usage_error(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main([str(tmp_path), "--keep-beeps", "--no-keep-beeps"])
    assert exc.value.code == 2


def test_cli_forced_without_numpy_exits_2_before_touching_files(tools, tmp_path, monkeypatch, capsys):
    src = beep_video(tmp_path, REGULAR)
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    monkeypatch.setattr(beeps, "available", lambda: False)
    code, cap = run_cli([src, "--keep-beeps"], capsys)
    assert code == 2 and "numpy" in cap.err and not (tmp_path / "timer-vocals.mp4").exists()


def test_cli_auto_without_numpy_notes_it_and_carries_on(tools, tmp_path, monkeypatch, capsys):
    src = beep_video(tmp_path, REGULAR)
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    monkeypatch.setattr(beeps, "available", lambda: False)
    code, cap = run_cli([src], capsys)
    assert code == 0 and cap.out.count("numpy is not installed") == 1 and (tmp_path / "timer-vocals.mp4").exists()


def test_cli_no_keep_beeps_never_needs_numpy(tools, tmp_path, monkeypatch, capsys):
    src = beep_video(tmp_path, REGULAR)
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    monkeypatch.setattr(beeps, "available", lambda: False)
    code, cap = run_cli([src, "--no-keep-beeps"], capsys)
    assert code == 0 and "numpy" not in cap.out


def test_dry_run_does_not_look_for_beeps(tmp_path, monkeypatch, capsys):
    src = beep_video(tmp_path, REGULAR)
    monkeypatch.setattr(beeps, "assess_wav", lambda *a: pytest.fail("analysis must not run"))
    code, _ = run_cli([src, "--dry-run"], capsys)
    assert code == 0
