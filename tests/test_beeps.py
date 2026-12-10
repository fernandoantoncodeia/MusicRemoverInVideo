"""Timer-beep detection, assessment and restoration, on synthetic audio (no ffmpeg needed)."""
import wave
from pathlib import Path

import numpy as np
import pytest

from vocals_only import beeps as B

RATE = B.RATE


def music(seconds, seed=0):
    """A chord that changes every few seconds plus a little noise: sustained, but never one pure tone."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * RATE)) / RATE
    x = np.zeros_like(t)
    for k in range(int(seconds // 3) + 1):
        sel = (t >= 3 * k) & (t < 3 * (k + 1))
        for f in (220 * 2 ** (rng.integers(0, 5) / 12), 330, 415 * 2 ** (rng.integers(0, 4) / 12), 880):
            x[sel] += 0.08 * np.sin(2 * np.pi * f * t[sel]) * (1 + 0.3 * np.sin(2 * np.pi * 5 * t[sel]))
    return x + rng.normal(0, 0.01, len(t))


def tone(x, start, length, hz=1000.0, level=0.3):
    a, b = int(start * RATE), int((start + length) * RATE)
    t = np.arange(b - a) / RATE
    x[a:b] += level * np.sin(2 * np.pi * hz * t)


def write_wav(path: Path, mono) -> Path:
    data = np.clip(np.rint(np.asarray(mono) * 32767), -32768, 32767).astype("<i2")
    stereo = np.stack([data, data], axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(stereo.tobytes())
    return path


def timer(seconds=60, period=8.0, first=5.0, hz=1000.0, length=0.4):
    x = music(seconds)
    starts = list(np.arange(first, seconds - 1, period))
    for s in starts:
        tone(x, s, length, hz)
    return x, starts


def assess(x, tmp_path):
    return B.assess_wav(write_wav(tmp_path / "o.wav", x))


def test_regular_timer_over_music_is_clear(tmp_path):
    for hz in (700.0, 1000.0, 2500.0):
        x, starts = timer(hz=hz)
        a = assess(x, tmp_path)
        assert a.verdict == B.CLEAR and a.count == len(starts)
        assert abs(a.pitch - hz) / hz < 0.03


def test_regular_timer_at_lower_level_is_still_clear(tmp_path):
    x = 0.4 * music(60)  # a quieter mix: the beep is half as loud, the music too
    for s in np.arange(5, 59, 8.0):
        tone(x, s, 0.4, 1000.0, level=0.15)
    assert assess(x, tmp_path).verdict == B.CLEAR


def test_four_loud_tones_at_odd_times_are_weak(tmp_path):
    x = music(60)
    for s in (3.0, 14.3, 27.9, 41.1):
        tone(x, s, 0.4)
    a = assess(x, tmp_path)
    assert a.verdict == B.WEAK and a.count == 4


def test_identical_beeps_at_irregular_times_are_clear(tmp_path):
    """A timer dropped by hand (a beep after each exercise) has no regular grid, but it is one steady tone."""
    x = music(300)
    starts = tuple(2 * v for v in (3.1, 9.7, 21.3, 24.9, 38.2, 51.6, 57.7, 66.1, 79.4, 88.0, 101.9, 113.3, 126.2, 140.1))
    for s in starts:
        tone(x, s, 0.4)
    a = assess(x, tmp_path)
    assert a.verdict == B.CLEAR and a.count == len(starts) and a.votes >= B.VOTES_CLEAR


def test_steady_low_pitch_tone_without_a_grid_is_not_clear(tmp_path):
    """Below 550 Hz a steady tone is most likely music: only a strict grid can make it clear."""
    x = music(300)
    for s in (3.1, 9.7, 21.3, 24.9, 38.2, 51.6, 57.7, 66.1, 79.4, 88.0, 101.9, 113.3, 126.2, 140.1):
        tone(x, 2 * s, 0.4, 500.0)
    assert assess(x, tmp_path).verdict == B.WEAK


def test_a_steady_tone_more_often_than_anyone_could_attend_is_not_clear(tmp_path):
    """Beeps every 4 s for 5 minutes (75 groups; at most about 16 are plausible) are sound, not a timer cue."""
    x = music(300)
    for s in np.arange(3, 296, 4.0):
        tone(x, s, 0.4)
    a = assess(x, tmp_path)
    assert a.verdict == B.WEAK and not B.attention_plausible(a.beeps, 300.0)


def test_countdown_groups_count_as_one_group_each():
    starts = [10, 11, 12, 13, 14, 60, 61, 62, 110]
    assert B.group_sizes(starts) == [5, 3, 1]


def test_few_identical_beeps_at_irregular_times_stay_weak(tmp_path):
    x = music(80)
    for s in (3.1, 9.7, 21.3, 24.9, 38.2, 51.6, 57.7, 66.1):
        tone(x, s, 0.4)
    assert assess(x, tmp_path).verdict == B.WEAK


def test_loud_tones_that_drift_and_vary_are_only_weak(tmp_path):
    """Loud, long tones near one pitch, but the pitch wanders and the level jumps: sound, not a timer."""
    x = music(80)
    for s, hz, lv in ((3.1, 990, 0.15), (9.7, 1010, 0.4), (21.3, 995, 0.2), (24.9, 1014, 0.5),
                      (38.2, 988, 0.12), (51.6, 1008, 0.35), (57.7, 992, 0.25), (66.1, 1012, 0.45)):
        tone(x, s, 0.4, hz, lv)
    a = assess(x, tmp_path)
    assert a.verdict == B.WEAK and a.votes < B.VOTES_CLEAR


def test_votes_tell_a_timer_from_voice_like_drift(tmp_path):
    x, starts = timer()
    a = assess(x, tmp_path)
    ballot = B.votes(a.beeps, 60.0)
    assert all(ballot.values()), ballot
    drift = [B.Beep(s, s + 0.4, 1000.0 + 14 * (i % 3 - 1), 0.1 + 0.05 * (i % 4)) for i, s in enumerate(starts)]
    ballot = B.votes(drift, 60.0)
    assert not ballot["tonal"] and not ballot["steady"]


def test_rhythm_share_accepts_loose_intervals_and_a_skipped_beep():
    assert B.rhythm_share([10, 30.6, 50.1, 70.9, 90.2, 109.8]) >= 0.9  # about every 20 s
    assert B.rhythm_share([10, 30, 50, 90, 110]) >= 0.9  # one beep skipped
    assert B.rhythm_share([3, 9.7, 21.3, 24.9, 38.2, 51.6, 57.7]) < 0.5
    assert B.rhythm_share([5, 5.4, 5.9]) == 0.0


def test_music_alone_is_none(tmp_path):
    assert assess(music(60), tmp_path).verdict == B.NONE


def test_one_or_two_tones_are_none(tmp_path):
    x = music(40)
    tone(x, 5, 0.4)
    tone(x, 25, 0.4)
    assert assess(x, tmp_path).verdict == B.NONE


def test_voice_like_harmonics_are_none(tmp_path):
    """A buzzing voice (a pitch with many harmonics) is not a pure tone."""
    x = music(60)
    for s in np.arange(5, 55, 8.0):
        t = np.arange(int(0.4 * RATE)) / RATE
        a = int(s * RATE)
        x[a:a + len(t)] += sum(0.08 * np.sin(2 * np.pi * 150 * h * t) for h in range(1, 12))
    assert assess(x, tmp_path).verdict == B.NONE


def test_short_and_quiet_tones_are_none(tmp_path):
    x = music(60)
    for s in np.arange(5, 55, 8.0):
        tone(x, s, 0.12, level=0.3)  # clicks: long enough to be candidates, too short to be beeps
        tone(x, s + 3, 0.4, level=0.03)  # quiet
    assert assess(x, tmp_path).verdict == B.NONE


def test_beep_interrupted_by_loud_noise_counts_once(tmp_path):
    x, starts = timer()
    rng = np.random.default_rng(1)
    for s in starts:
        a = int((s + 0.2) * RATE)
        x[a:a + int(0.03 * RATE)] += rng.normal(0, 0.5, int(0.03 * RATE))
    a = assess(x, tmp_path)
    assert a.verdict == B.CLEAR and a.count == len(starts)


def test_beeps_at_the_edges_of_the_file(tmp_path):
    x = music(50)
    starts = [0.05, 10, 20, 30, 40, 49.5]
    for s in starts:
        tone(x, s, 0.4 if s < 49 else 0.45)
    a = assess(x, tmp_path)
    assert a.verdict in (B.CLEAR, B.WEAK) and a.count >= 5


def test_restore_adds_only_the_beep_band_and_nothing_else(tmp_path):
    x, starts = timer()
    original = write_wav(tmp_path / "o.wav", x)
    vocals_signal = 0.05 * np.sin(2 * np.pi * 300 * np.arange(len(x)) / RATE)  # "voice", beeps and music removed
    vocals = write_wav(tmp_path / "v.wav", vocals_signal)
    before = B._open(vocals).astype(np.int32).copy()
    a = B.assess_wav(original)
    report = B.restore(original, vocals, a.beeps)
    after = B._open(vocals).astype(np.int32)
    assert len(report.restored) == len(starts) and report.rejected == 0
    assert after.shape == before.shape  # nothing moved, same length
    changed = np.flatnonzero((after != before).any(axis=1)) / RATE
    assert all(any(s - 0.1 <= t <= s + 0.5 for s in starts) for t in changed)  # only during beeps
    # during a beep the added sound is the tone, not the music: its energy outside the band is far below the music's
    s = starts[2]
    a0, a1 = int((s + 0.05) * RATE), int((s + 0.35) * RATE)
    added = (after - before)[a0:a1, 0].astype(float)
    spec = np.abs(np.fft.rfft(added)) ** 2
    freqs = np.fft.rfftfreq(len(added), 1 / RATE)
    in_band = spec[np.abs(freqs - 1000) <= 150].sum()
    assert in_band > 0.95 * spec.sum()
    music_energy = (np.abs(np.fft.rfft(x[a0:a1] * 32767 - x[a0:a1] * 0)) ** 2)
    music_out = music_energy[np.abs(freqs - 1000) > 150].sum()
    assert spec[np.abs(freqs - 1000) > 150].sum() < music_out * 1e-2  # at least 20 dB below the music


def test_restored_beep_has_faded_edges(tmp_path):
    x, starts = timer()
    original = write_wav(tmp_path / "o.wav", x)
    vocals = write_wav(tmp_path / "v.wav", np.zeros(len(x)))
    B.restore(original, vocals, B.assess_wav(original).beeps)
    y = B._open(vocals)[:, 0].astype(float) / 32768
    s = starts[1]
    a = int((s - 0.1) * RATE)
    window = y[a: a + int(0.8 * RATE)]
    assert np.abs(np.diff(window)).max() < 0.06  # no click: a hard cut of a 0.3 tone would jump by ~0.3


def test_a_beep_the_vocals_already_have_is_not_added_again(tmp_path):
    x, _ = timer()
    original = write_wav(tmp_path / "o.wav", x)
    vocals = write_wav(tmp_path / "v.wav", x)  # nothing was removed
    before = B._open(vocals).copy()
    report = B.restore(original, vocals, B.assess_wav(original).beeps)
    assert report.restored == [] and report.rejected > 0
    assert (B._open(vocals) == before).all()


def test_wav_with_extra_chunks_is_read_correctly(tmp_path):
    x, starts = timer(seconds=30)
    plain = write_wav(tmp_path / "plain.wav", x)
    raw = plain.read_bytes()
    extra = b"LIST" + (8).to_bytes(4, "little") + b"INFOabcd"
    padded = tmp_path / "padded.wav"
    padded.write_bytes(raw[:12] + extra + raw[12:])
    assert (B._open(padded) == B._open(plain)).all()


def test_restore_onto_silence_without_the_vocals_test(tmp_path):
    x, starts = timer()
    original = write_wav(tmp_path / "o.wav", x)
    base = tmp_path / "b.wav"
    B.write_silence(base, len(x))
    assert len(B._open(base)) == len(x) and not B._open(base).any()
    report = B.restore(original, base, B.assess_wav(original).beeps, check_vocals=False)
    y = B._open(base).astype(np.int32)
    assert len(report.restored) == len(starts) and len(y) == len(x)
    loud = np.flatnonzero(np.abs(y[:, 0]) > 500) / RATE
    assert all(any(s - 0.1 <= t <= s + 0.5 for s in starts) for t in loud)  # silent outside the beeps
    for s in starts:  # and each beep is there
        assert np.abs(y[int((s + 0.1) * RATE): int((s + 0.3) * RATE), 0]).max() > 2000


def test_write_silence_has_the_exact_length(tmp_path):
    B.write_silence(tmp_path / "s.wav", 300001)
    with wave.open(str(tmp_path / "s.wav")) as w:
        assert (w.getnframes(), w.getnchannels(), w.getframerate(), w.getsampwidth()) == (300001, 2, RATE, 2)


def test_beeps_results_are_recognised_as_own_outputs_and_named(tmp_path):
    from vocals_only.discovery import BEEPS_SUFFIX, derive_output, is_output_name, is_video
    assert is_output_name(Path("a-beeps.mp4")) and is_output_name(Path("a-beeps.partial.mp4"))
    assert not is_video(Path("a-beeps.mp4")) and is_video(Path("a.mp4"))
    assert derive_output(Path("D:/v/a.mp4"), None, None, None, BEEPS_SUFFIX) == Path("D:/v/a-beeps.mp4")
    assert derive_output(Path("D:/v/a.mp4"), None, None, None) == Path("D:/v/a-vocals.mp4")
