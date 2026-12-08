import wave
from pathlib import Path

import pytest

from vocals_only.codecs import audio_encoder, faststart_args, unsignalled_delay
from vocals_only.discovery import derive_output, find_videos, is_output_name, is_video, plan_jobs
from vocals_only.errors import OutputConflict, UsageError
from vocals_only.probe import parse_probe
from vocals_only.segments import RATE, cut_wav, join_wavs, plan_segments, wav_frames


def touch(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    return path


# discovery -------------------------------------------------------------------------------------------------------
def test_video_recognition_is_case_insensitive_and_ignores_outputs(tmp_path):
    assert is_video(Path("a.MP4")) and is_video(Path("a.mkv"))
    assert not is_video(Path("notes.pdf")) and not is_video(Path("pic.png"))
    assert not is_video(Path("a-vocals.mp4")) and not is_video(Path("a-VOCALS.partial.mp4"))
    assert is_output_name(Path("x-vocals.mp4"))


def test_folder_non_recursive_vs_recursive(tmp_path):
    touch(tmp_path / "a.mp4"); touch(tmp_path / "b.txt"); touch(tmp_path / "sub" / "c.mkv")
    touch(tmp_path / "a-vocals.mp4")
    flat = [p.name for p in find_videos(tmp_path, recursive=False)]
    deep = [p.name for p in find_videos(tmp_path, recursive=True)]
    assert flat == ["a.mp4"]
    assert deep == ["a.mp4", "c.mkv"]


def test_output_dir_inside_input_tree_is_not_rescanned(tmp_path):
    touch(tmp_path / "a.mp4"); touch(tmp_path / "out" / "z.mp4")
    assert [p.name for p in find_videos(tmp_path, True, exclude_dir=tmp_path / "out")] == ["a.mp4"]


def test_default_output_is_beside_source_with_suffix(tmp_path):
    src = tmp_path / "lesson01.mp4"
    assert derive_output(src, None, None, None) == tmp_path / "lesson01-vocals.mp4"


def test_output_dir_keeps_relative_subfolders_and_adds_suffix(tmp_path):
    src = tmp_path / "in" / "mod1" / "Lesson.MKV"
    out = tmp_path / "clean"
    assert derive_output(src, tmp_path / "in", out, None) == out / "mod1" / "Lesson-vocals.MKV"
    assert derive_output(src, None, out, None) == out / "Lesson-vocals.MKV"


def test_output_file_wins_and_refuses_original(tmp_path):
    src = touch(tmp_path / "a.mp4")
    assert derive_output(src, None, tmp_path / "d", tmp_path / "x.mkv") == tmp_path / "x.mkv"
    with pytest.raises(OutputConflict):
        derive_output(src, None, None, src)


def test_plan_jobs_errors(tmp_path):
    with pytest.raises(UsageError):
        plan_jobs(tmp_path / "nope", False, None, None)
    touch(tmp_path / "a.mp4")
    with pytest.raises(UsageError):
        plan_jobs(tmp_path, False, None, tmp_path / "o.mp4")
    with pytest.raises(UsageError):
        plan_jobs(tmp_path / "a.mp4", False, None, tmp_path / "noext")
    assert plan_jobs(tmp_path / "a.mp4", False, None, None)[0].output == tmp_path / "a-vocals.mp4"


# probe parsing -----------------------------------------------------------------------------------------------------
def test_parse_probe():
    info = parse_probe({
        "format": {"duration": "10.5"},
        "streams": [
            {"index": 0, "codec_type": "video", "disposition": {}},
            {"index": 1, "codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2,
             "start_time": "0.5", "duration": "10.0", "disposition": {"default": 1},
             "tags": {"language": "eng", "DURATION": "00:00:10.000", "handler_name": "Sound"}},
            {"index": 2, "codec_type": "audio", "codec_name": "ac3", "sample_rate": "44100", "channels": 6,
             "tags": {"DURATION": "00:01:02.500", "title": "Commentary"}},
            {"index": 3, "codec_type": "subtitle"},
        ],
    })
    assert info.has_video and info.has_subtitles and info.format_duration == 10.5
    a, b = info.audio
    assert (a.position, a.index, a.sample_rate, a.start_time, a.default) == (0, 1, 48000, 0.5, True)
    assert a.tags == {"language": "eng", "handler_name": "Sound"}
    assert (b.position, b.channels, b.duration) == (1, 6, 62.5)


def test_cover_art_is_not_video():
    info = parse_probe({"streams": [{"index": 0, "codec_type": "video", "disposition": {"attached_pic": 1}}]})
    assert not info.has_video


# codecs --------------------------------------------------------------------------------------------------------------
def test_codec_table():
    assert audio_encoder(".mp4")[:2] == ["-c:a", "aac"]
    assert audio_encoder(".WEBM")[:2] == ["-c:a", "libopus"]
    assert audio_encoder(".avi")[:2] == ["-c:a", "libmp3lame"]
    assert audio_encoder(".unknown")[:2] == ["-c:a", "aac"]
    assert faststart_args(".mp4") and not faststart_args(".mkv")


# segment planning --------------------------------------------------------------------------------------------------
def test_single_segment_when_short():
    assert len(plan_segments(1000, 5000)) == 1


@pytest.mark.parametrize("total,limit", [(100_000, 30_000), (7_654_321, 1_000_000), (90_001, 90_000)])
def test_segments_tile_exactly(total, limit):
    segs = plan_segments(total, limit, overlap=500)
    assert segs[0].core_start == 0 and segs[-1].core_end == total
    for left, right in zip(segs, segs[1:]):
        assert left.core_end == right.core_start
    for s in segs:
        assert s.in_start <= s.core_start and s.core_end <= s.in_end and s.core_end - s.core_start <= limit
    assert sum(s.core_end - s.core_start for s in segs) == total


def _write(path, frames):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(b"".join(i.to_bytes(2, "little", signed=True) * 2 for i in frames))


def test_cut_and_join_are_sample_exact(tmp_path):
    src = tmp_path / "s.wav"
    _write(src, range(1000))
    a, b, c = tmp_path / "a.wav", tmp_path / "b.wav", tmp_path / "c.wav"
    cut_wav(src, a, 0, 400); cut_wav(src, b, 400, 777); cut_wav(src, c, 777, 1000)
    out = tmp_path / "j.wav"
    join_wavs([a, b, c], out)
    assert wav_frames(out) == 1000 and out.read_bytes()[44:] == src.read_bytes()[44:]


def test_cut_past_end_pads_silence(tmp_path):
    src = tmp_path / "s.wav"
    _write(src, range(1, 11))
    out = tmp_path / "o.wav"
    cut_wav(src, out, 5, 15)
    assert wav_frames(out) == 10


def test_only_avi_mp3_has_unsignalled_encoder_delay():
    assert unsignalled_delay(".avi") == unsignalled_delay(".AVI") == 1105
    assert unsignalled_delay(".mp4") == unsignalled_delay(".mkv") == 0
