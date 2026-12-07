"""Beep keeping through the whole pipeline and the command line, with a Demucs stand-in that removes the beep tone."""
import subprocess

import numpy as np
import pytest

from conftest import ffmpeg, probe_file, video_md5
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


# --- --only-beeps ----------------------------------------------------------------------------------------------------

@pytest.fixture
def no_demucs(tools):
    """Tools without a separation engine: any use of Demucs in beeps-only mode would crash the test."""
    tools.demucs = None
    return tools


def run_only(tools, src, **kw):
    out = src.with_name(src.stem + "-beeps" + src.suffix)
    msgs = []
    status = process_file(src, out, tools, Options(only_beeps=True, **kw), msgs.append)
    return status, out, msgs


def loudness(path, start, length):
    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{start}", "-t", f"{length}", "-i", str(path), "-map", "0:a:0",
         "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    return float(np.sqrt((x.astype(float) ** 2).mean())) if len(x) else 0.0


def test_only_beeps_keeps_the_beeps_and_nothing_else(no_demucs, tmp_path):
    src = beep_video(tmp_path, REGULAR)
    status, out, msgs = run_only(no_demucs, src)
    assert status == "done" and any("kept 6 beeps" in m for m in msgs)
    assert video_md5(out) == video_md5(src)
    for s in REGULAR:
        assert loudness(out, s + 0.05, 0.3) > 0.05  # the beep is there
    for gap in (0.5, 9.0, 16.0, 33.0):
        assert loudness(out, gap, 1.0) < 0.002  # silence: no music, no voice
    a, b = probe_file(src).audio[0], probe_file(out).audio[0]
    assert abs((b.start_time + b.duration) - (a.start_time + a.duration)) < 0.05
    assert (b.sample_rate, b.channels) == (a.sample_rate, a.channels)


def test_only_beeps_keeps_weak_signs_without_a_warning(no_demucs, tmp_path):
    src = beep_video(tmp_path, ODD)
    status, out, msgs = run_only(no_demucs, src)
    assert status == "done" and any("kept 4 beeps" in m for m in msgs)


def test_only_beeps_skips_a_video_without_beeps(no_demucs, tmp_path):
    src = beep_video(tmp_path, [])
    status, out, msgs = run_only(no_demucs, src)
    assert status == "skipped" and not out.exists() and any("no timer beeps found" in m for m in msgs)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["timer.mp4", "timer.mp4.wav"]  # nothing left behind


def test_only_beeps_stream_without_beeps_is_silent_in_a_video_that_has_some(no_demucs, tmp_path):
    x1 = music(50)
    for s in REGULAR:
        tone(x1, s, 0.4)
    w1, w2 = write_wav(tmp_path / "1.wav", x1), write_wav(tmp_path / "2.wav", music(50, seed=3))
    src = tmp_path / "two.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc=duration=50:size=160x120:rate=25", "-i", w1, "-i", w2, "-map", "0:v", "-map", "1:a",
           "-map", "2:a", "-c:v", "mpeg4", "-q:v", "5", "-c:a", "aac", "-shortest", src)
    status, out, msgs = run_only(no_demucs, src)
    assert status == "done" and len(probe_file(out).audio) == 2
    assert loudness(out, REGULAR[1] + 0.05, 0.3) > 0.05
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(out), "-map", "0:a:1", "-ac", "1", "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    assert np.abs(np.frombuffer(raw, dtype=np.float32)).max() < 0.002


def test_cli_only_beeps_names_the_result_and_needs_no_demucs(tools, tmp_path, monkeypatch, capsys):
    src = beep_video(tmp_path, REGULAR)
    seen = {}

    def deps(demucs_cmd, device, need_demucs=True):
        seen["need_demucs"] = need_demucs
        tools.demucs = None
        return tools
    monkeypatch.setattr(cli, "check_dependencies", deps)
    code, cap = run_cli([src, "--only-beeps"], capsys)
    assert code == 0 and seen["need_demucs"] is False and (tmp_path / "timer-beeps.mp4").exists()
    assert "Demucs" not in cap.out
    code, cap = run_cli([tmp_path, "--only-beeps"], capsys)  # rerun: neither result is taken as an input
    assert code == 0 and "Processed 0, skipped 1" in cap.out  # only the original is an input; its result exists
    assert sorted(p.name for p in tmp_path.glob("*.mp4")) == ["timer-beeps.mp4", "timer.mp4"]


def test_cli_only_beeps_conflicts_and_numpy(tools, tmp_path, monkeypatch, capsys):
    src = beep_video(tmp_path, REGULAR)
    for other in ("--keep-beeps", "--no-keep-beeps"):
        with pytest.raises(SystemExit) as exc:
            cli.main([str(src), "--only-beeps", other])
        assert exc.value.code == 2
    monkeypatch.setattr(beeps, "available", lambda: False)
    code, cap = run_cli([src, "--only-beeps"], capsys)
    assert code == 2 and "numpy" in cap.err and not (tmp_path / "timer-beeps.mp4").exists()


def test_dry_run_with_only_beeps_shows_the_beeps_name(tmp_path, capsys):
    src = beep_video(tmp_path, REGULAR)
    code, cap = run_cli([src, "--only-beeps", "--dry-run"], capsys)
    assert code == 0 and "timer-beeps.mp4" in cap.out


def test_only_beeps_with_a_clear_timer_drops_stray_tones(no_demucs, tmp_path):
    """Regression (found by the real validation): voice/music tones of another pitch must not ride along."""
    x = music(60)
    for s in REGULAR:
        tone(x, s, 0.4)  # the timer, 1 kHz
    for s in (7.0, 19.0, 31.0, 52.0):
        tone(x, s, 0.4, hz=520.0)  # four loud, long tones of another pitch: beep-like but not a timer
    wav = write_wav(tmp_path / "s.wav", x)
    src = tmp_path / "stray.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc=duration=60:size=160x120:rate=25", "-i", wav, "-map", "0:v", "-map", "1:a",
           "-c:v", "mpeg4", "-q:v", "5", "-c:a", "aac", "-shortest", src)
    status, out, msgs = run_only(no_demucs, src)
    assert status == "done" and any("kept 6 beeps at 1000 Hz" in m or "kept 6 beeps at 99" in m for m in msgs)
    assert loudness(out, 19.05, 0.3) < 0.002 and loudness(out, REGULAR[2] + 0.05, 0.3) > 0.05
