import os
import sys
from pathlib import Path

import pytest

from conftest import FAKE, make_video, onset_seconds, probe_file, video_md5
from vocals_only import cli, pipeline
from vocals_only.errors import ProcessingError
from vocals_only.pipeline import Options, process_file

pytestmark = pytest.mark.ffmpeg


def run_one(tools, src, out=None, **kw):
    out = out or src.with_name(src.stem + "-vocals" + src.suffix)
    msgs = []
    status = process_file(src, out, tools, Options(**kw), msgs.append)
    return status, out, msgs


def test_video_copied_audio_in_sync_with_offset(tools, tmp_path):
    src = make_video(tmp_path / "lesson.mp4", duration=6, audio_offset=0.5)
    before = probe_file(src)
    status, out, _ = run_one(tools, src)
    after = probe_file(out)
    assert status == "done"
    assert video_md5(out) == video_md5(src)  # video stream copied, not re-encoded
    a0, a1 = before.audio[0], after.audio[0]
    assert abs(a1.start_time - a0.start_time) < 0.03
    assert abs((a1.start_time + a1.duration) - (a0.start_time + a0.duration)) < 0.03
    assert abs(onset_seconds(out) - onset_seconds(src)) < 0.03
    assert (a1.sample_rate, a1.channels) == (a0.sample_rate, a0.channels)


def test_original_is_untouched(tools, tmp_path):
    src = make_video(tmp_path / "a.mp4")
    data = src.read_bytes()
    run_one(tools, src)
    assert src.read_bytes() == data
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a-vocals.mp4", "a.mp4"]


def test_long_input_in_segments_has_no_drift(tools, tmp_path):
    src = make_video(tmp_path / "long.mp4", duration=10, burst=(7.3, 7.8))
    log = tmp_path / "calls.log"
    os.environ["FAKE_DEMUCS_LOG"] = str(log)
    try:
        _, out, _ = run_one(tools, src, segment_minutes=0.05)  # 3 s segments
    finally:
        del os.environ["FAKE_DEMUCS_LOG"]
    assert len(log.read_text().splitlines()) >= 4
    assert abs(onset_seconds(out) - onset_seconds(src)) < 0.03
    new, old = probe_file(out).audio[0], probe_file(src).audio[0]
    assert abs((new.start_time + new.duration) - (old.start_time + old.duration)) < 0.03


def test_multiple_audio_streams_keep_order_and_tags(tools, tmp_path):
    src = make_video(tmp_path / "m.mp4", audio_streams=2)
    _, out, _ = run_one(tools, src)
    info = probe_file(out)
    assert [a.tags.get("language") for a in info.audio] == ["eng", "spa"]
    assert abs(onset_seconds(out, 1) - onset_seconds(src, 1)) < 0.03


def test_other_containers_and_rates(tools, tmp_path):
    src = tmp_path / "m.mkv"
    make_video(src, rate=48000, channels=1)
    _, out, _ = run_one(tools, src)
    a = probe_file(out).audio[0]
    assert (a.sample_rate, a.channels) == (48000, 1)


def test_no_audio_is_skipped(tools, tmp_path):
    src = make_video(tmp_path / "silent.mp4", with_audio=False)
    status, out, msgs = run_one(tools, src)
    assert status == "skipped" and not out.exists() and "no audio" in msgs[-1]


def test_existing_output_is_skipped_unless_overwrite(tools, tmp_path):
    src = make_video(tmp_path / "a.mp4")
    out = tmp_path / "a-vocals.mp4"
    out.write_bytes(b"keep me")
    assert run_one(tools, src)[0] == "skipped" and out.read_bytes() == b"keep me"
    assert run_one(tools, src, overwrite=True)[0] == "done" and out.read_bytes() != b"keep me"


def test_demucs_failure_leaves_nothing_behind(tools, tmp_path, monkeypatch):
    src = make_video(tmp_path / "a.mp4")
    monkeypatch.setenv("FAKE_DEMUCS_FAIL", "1")
    with pytest.raises(ProcessingError, match="simulated failure"):
        run_one(tools, src)
    assert [p.name for p in tmp_path.iterdir()] == ["a.mp4"]


def test_interrupt_cleans_partial_and_temp(tools, tmp_path, monkeypatch):
    src = make_video(tmp_path / "a.mp4")
    seen = {}

    def boom(tools_, model, wav_in, workdir):
        seen["workdir"] = workdir
        (tmp_path / "a-vocals.partial.mp4").write_bytes(b"half")
        raise KeyboardInterrupt

    monkeypatch.setattr(pipeline, "separate_vocals", boom)
    with pytest.raises(KeyboardInterrupt):
        run_one(tools, src)
    assert [p.name for p in tmp_path.iterdir()] == ["a.mp4"]
    assert not seen["workdir"].exists()


def run_cli(args, capsys):
    code = cli.main([str(a) for a in args])
    return code, capsys.readouterr()


def test_batch_continues_after_a_bad_file(tools, tmp_path, monkeypatch, capsys):
    folder = tmp_path / "vids"
    folder.mkdir()
    make_video(folder / "a.mp4")
    (folder / "b.mp4").write_bytes(b"this is not a video")
    make_video(folder / "c.mp4")
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    code, cap = run_cli([folder], capsys)
    assert code == 1
    assert (folder / "a-vocals.mp4").exists() and (folder / "c-vocals.mp4").exists()
    assert not (folder / "b-vocals.mp4").exists()
    assert "Processed 2, skipped 0, failed 1 of 3" in cap.out and "FAILED" in cap.out and "b.mp4" in cap.out


def test_rerun_on_processed_folder_does_nothing_new(tools, tmp_path, monkeypatch, capsys):
    make_video(tmp_path / "a.mp4")
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    assert run_cli([tmp_path], capsys)[0] == 0
    code, cap = run_cli([tmp_path], capsys)
    assert code == 0 and "Processed 0, skipped 1, failed 0" in cap.out
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a-vocals.mp4", "a.mp4"]


def test_recursive_with_output_dir_mirrors_tree(tools, tmp_path, monkeypatch, capsys):
    root = tmp_path / "in"
    (root / "m1").mkdir(parents=True)
    make_video(root / "top.mp4")
    make_video(root / "m1" / "deep.mp4")
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    out = tmp_path / "out"
    code, _ = run_cli([root, "-r", "-o", out], capsys)
    assert code == 0
    assert (out / "top-vocals.mp4").exists() and (out / "m1" / "deep-vocals.mp4").exists()
    assert not list(root.rglob("*-vocals*"))


def test_non_recursive_ignores_subfolders(tools, tmp_path, monkeypatch, capsys):
    (tmp_path / "sub").mkdir()
    make_video(tmp_path / "top.mp4")
    make_video(tmp_path / "sub" / "deep.mp4")
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    run_cli([tmp_path], capsys)
    assert (tmp_path / "top-vocals.mp4").exists() and not (tmp_path / "sub" / "deep-vocals.mp4").exists()


def test_dry_run_writes_nothing_and_needs_no_tools(tmp_path, monkeypatch, capsys):
    make_video(tmp_path / "a.mp4")
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: pytest.fail("must not be called"))
    code, cap = run_cli([tmp_path, "--dry-run"], capsys)
    assert code == 0 and "a-vocals.mp4" in cap.out
    assert [p.name for p in tmp_path.iterdir()] == ["a.mp4"]


def test_output_file_with_folder_is_rejected_before_work(tmp_path, capsys):
    make_video(tmp_path / "a.mp4")
    code, cap = run_cli([tmp_path, "--output-file", tmp_path / "x.mp4"], capsys)
    assert code == 2 and "single input file" in cap.err


def test_missing_path_and_missing_ffmpeg(tmp_path, monkeypatch, capsys):
    assert run_cli([tmp_path / "nope.mp4"], capsys)[0] == 2
    make_video(tmp_path / "a.mp4")
    monkeypatch.setenv("VOCALS_ONLY_FFMPEG", str(tmp_path / "no-such-ffmpeg"))
    code, cap = run_cli([tmp_path / "a.mp4"], capsys)
    assert code == 2 and "VOCALS_ONLY_FFMPEG" in cap.err and not (tmp_path / "a-vocals.mp4").exists()


def test_paths_with_spaces_and_non_ascii(tools, tmp_path, monkeypatch, capsys):
    folder = tmp_path / "Lección número 1 — ñandú"
    folder.mkdir()
    src = make_video(folder / "vídeo de prueba ñ 日本.mp4")
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    code, _ = run_cli([src], capsys)
    assert code == 0 and (folder / "vídeo de prueba ñ 日本-vocals.mp4").exists()


def test_output_file_param_single_file(tools, tmp_path, monkeypatch, capsys):
    src = make_video(tmp_path / "a.mp4")
    monkeypatch.setattr(cli, "check_dependencies", lambda *a, **k: tools)
    dest = tmp_path / "new folder" / "clean.mp4"
    code, _ = run_cli([src, "--output-file", dest], capsys)
    assert code == 0 and dest.exists()
    assert run_cli([src, "--output-file", src], capsys)[0] == 2


def test_container_that_starts_late_keeps_audio_aligned_with_video(tools, tmp_path):
    """Regression: a source whose whole timeline starts at 1.5 s (common in downloaded videos) lost its alignment."""
    from conftest import ffmpeg
    base = make_video(tmp_path / "base.mp4", duration=6, burst=(3.0, 3.5))
    src = tmp_path / "late.mp4"
    ffmpeg("-i", base, "-c", "copy", "-output_ts_offset", "1.5", src)
    before = probe_file(src)
    assert before.start_time > 1.0
    _, out, _ = run_one(tools, src)
    after = probe_file(out)
    rel_before = onset_seconds(src) - before.start_time
    rel_after = onset_seconds(out) - after.start_time
    assert abs(rel_after - rel_before) < 0.03
    assert abs(after.audio[0].start_time - after.start_time - (before.audio[0].start_time - before.start_time)) < 0.03


@pytest.mark.parametrize("rate", [44100, 48000])
def test_avi_mp3_output_is_not_delayed_by_encoder_priming(tools, tmp_path, rate):
    """Regression: MP3 in AVI has no header to skip the encoder delay, so the audio played ~23 ms late and failed the check."""
    from conftest import ffmpeg
    base = make_video(tmp_path / "base.mp4", duration=6, burst=(3.0, 3.5))
    src = tmp_path / "old.avi"
    ffmpeg("-i", base, "-c:v", "copy", "-c:a", "libmp3lame", "-ar", rate, "-b:a", "128k", src)
    status, out, _ = run_one(tools, src)
    assert status == "done"
    assert abs(onset_seconds(out) - onset_seconds(src)) < 0.012
