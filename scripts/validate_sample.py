"""Real validation: run the tool on the sample video and compare original against transformed.

Usage:
    python scripts/validate_sample.py [--sample PATH] [--out DIR] [--excerpt SECONDS] [--report FILE]
                                      [--demucs-cmd CMD] [--device auto|cpu|cuda|mps]

Two scenarios, both on the real sample and a real Demucs:

  as-is       The sample itself goes through the tool. The transformed video must keep the voice, keep the video
              bit-identical and stay in sync (nothing to remove if the sample has no music).
  with-music  Synthetic music is mixed into the sample's audio at the level of the voice. The transformed video is
              compared with the CLEAN original: the voice must come back, the music must be gone, no drift.

  with-beeps  Music and a regular timer beep (1 kHz, 0.4 s, every 20 s) are mixed in; the tool runs with no beep option, so
              it must notice the timer by itself. Every beep must come back, the music must still be gone, sync holds.

  only-beeps  The with-beeps mix goes through `--only-beeps` (no Demucs): the output must hold the beeps and, outside
              them, nothing: everything else at least 40 dB below the voice. Structure and sync as above.

Exit status 0 when every check passes. Needs ffmpeg/ffprobe, numpy and a working Demucs
(set VOCALS_ONLY_DEMUCS_CMD, or run with the Python that has Demucs installed).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from vocals_only import cli  # noqa: E402
from vocals_only.probe import MediaInfo, parse_probe  # noqa: E402

DEFAULT_SAMPLE = ROOT / "sample" / "10_Min_Bis and Tris.mp4"

# --- thresholds -------------------------------------------------------------------------------------------------
RATE = 16000  # analysis rate, Hz
HOP = 80  # 5 ms
WIN = 320  # 20 ms
MAX_LAG_MS = 25.0  # allowed lag between the voice in the original and in the output, at every probe point
MAX_LAG_SPREAD_MS = 15.0  # allowed spread of the lag across probe points (drift)
MIN_CORRELATION = 0.4  # envelope correlation at the best lag, for probe windows that contain voice (the with-music reference still has music in it)
PROBE_WINDOW_S = 20.0
PROBE_POINTS = 6
END_TOLERANCE_MS = 30.0  # one audio frame plus margin
VOICE_FLOOR_DB = -50.0  # output frames above this count as voiced
MIN_VOICE_SNR_DB = 15.0  # as-is: the output must equal the original voice to within this signal-to-error ratio
MIN_VOICE_SNR_WITH_MUSIC_DB = 8.0  # with-music: output vs clean voice
MIN_MUSIC_ATTENUATION_DB = 9.0  # with-music: injected music energy over ALL the error left in the output (a lower bound
#                                 on the real attenuation: it also counts voice distortion and AAC noise)
BEEP_HZ, BEEP_SECONDS, BEEP_PERIOD, BEEP_FIRST, BEEP_LEVEL = 1000.0, 0.4, 20.0, 10.0, 0.3
MAX_OUTSIDE_BEEPS_DB = -40.0  # only-beeps: energy outside the beep windows, relative to the voice
MIN_BEEP_RETURN = 0.3  # energy near the beep pitch in the output, as a share of the mix's, in every beep window
MUSIC_LEVEL_DB = 0.0  # injected music RMS relative to the voice RMS


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    metrics: Dict[str, float] = field(default_factory=dict)


def _run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, **kw)


def probe(path: Path) -> MediaInfo:
    out = _run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path],
               text=True, encoding="utf-8").stdout
    return parse_probe(json.loads(out))


def raw_probe(path: Path) -> dict:
    out = _run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", "-show_chapters",
                path], text=True, encoding="utf-8").stdout
    return json.loads(out)


def video_hash(path: Path) -> str:
    """Hash of the video packets exactly as stored (stream copy to the md5 muxer)."""
    out = _run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-map", "0:v", "-c", "copy", "-f", "md5", "-"],
               text=True).stdout
    return out.strip()


def decode_errors(path: Path) -> str:
    """Anything ffmpeg complains about while decoding every stream to nothing."""
    proc = _run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "null", "-"], text=True, errors="replace")
    return proc.stderr.strip()


def decode_mono(path: Path, start_time: float, seconds: Optional[float] = None) -> np.ndarray:
    """First audio stream as mono float32 at 16 kHz on the container's timeline (leading gap padded with silence)."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", RATE]
    if seconds:
        cmd += ["-t", seconds]
    cmd += ["-f", "f32le", "-"]
    data = np.frombuffer(_run(cmd).stdout, dtype=np.float32)
    lead = int(round(max(start_time, 0.0) * RATE))
    return np.concatenate([np.zeros(lead, dtype=np.float32), data])


def envelope(x: np.ndarray) -> np.ndarray:
    """RMS per 5 ms hop (20 ms window)."""
    n = (len(x) - WIN) // HOP
    if n <= 0:
        return np.zeros(0, dtype=np.float32)
    idx = np.arange(WIN)[None, :] + HOP * np.arange(n)[:, None]
    return np.sqrt((x[idx] ** 2).mean(axis=1)).astype(np.float32)


def to_db(x: np.ndarray) -> np.ndarray:
    return 20 * np.log10(np.maximum(x, 1e-7))


def best_lag(ref: np.ndarray, test: np.ndarray, max_lag: int) -> tuple:
    """Lag (hops) of ``test`` relative to ``ref`` maximizing the correlation of their dB envelopes, and that peak."""
    a = np.clip(to_db(ref), -70, 0)
    b = np.clip(to_db(test), -70, 0)
    n = min(len(a), len(b)) - 2 * max_lag
    if n <= 0:
        return 0, 0.0
    a0 = a[max_lag:max_lag + n]
    a0 = (a0 - a0.mean()) / (a0.std() + 1e-9)
    best = (0, -2.0)
    for lag in range(-max_lag, max_lag + 1):
        seg = b[max_lag + lag:max_lag + lag + n]
        seg = (seg - seg.mean()) / (seg.std() + 1e-9)
        c = float((a0 * seg).mean())
        if c > best[1]:
            best = (lag, c)
    return best


# --- checks -----------------------------------------------------------------------------------------------------------
def check_structure(src: Path, out: Path) -> List[Check]:
    a, b = raw_probe(src), raw_probe(out)
    ia, ib = parse_probe(a), parse_probe(b)
    checks = []
    same = (len(ia.audio), [(s.sample_rate, s.channels) for s in ia.audio]) == (
        len(ib.audio), [(s.sample_rate, s.channels) for s in ib.audio])
    checks.append(Check("audio streams: count, sample rate, channels", same,
                        f"original {[(s.sample_rate, s.channels) for s in ia.audio]}, "
                        f"output {[(s.sample_rate, s.channels) for s in ib.audio]}"))
    tags_ok = [s.tags.get("language") for s in ia.audio] == [s.tags.get("language") for s in ib.audio]
    checks.append(Check("audio language tags kept", tags_ok, ""))
    ha, hb = video_hash(src), video_hash(out)
    checks.append(Check("video stream bit-identical (not re-encoded)", ha == hb, f"md5 {ha[-12:]} vs {hb[-12:]}"))
    va = [s for s in a["streams"] if s["codec_type"] == "video"]
    vb = [s for s in b["streams"] if s["codec_type"] == "video"]
    checks.append(Check("video start time and duration unchanged",
                        len(va) == len(vb) and all(
                            abs(float(x.get("start_time", 0)) - float(y.get("start_time", 0))) < 0.001
                            and abs(float(x.get("duration", 0)) - float(y.get("duration", 0))) < 0.001
                            for x, y in zip(va, vb)),
                        f"start {[x.get('start_time') for x in va]} vs {[y.get('start_time') for y in vb]}"))
    checks.append(Check("chapters kept", len(a.get("chapters", [])) == len(b.get("chapters", [])), ""))
    return checks


def check_integrity(out: Path) -> Check:
    err = decode_errors(out)
    return Check("output decodes without errors", not err, err[:300] or "clean")


def check_sync(src: Path, out: Path, seconds: Optional[float]) -> List[Check]:
    ia, ib = probe(src), probe(out)
    sa, sb = ia.audio[0], ib.audio[0]
    ends = abs((sb.start_time + (sb.duration or 0)) - (sa.start_time + (sa.duration or 0))) * 1000
    start = abs(sb.start_time - sa.start_time) * 1000
    checks = [Check("audio start/end positions preserved", ends <= END_TOLERANCE_MS and start <= END_TOLERANCE_MS,
                    f"start differs {start:.1f} ms, end differs {ends:.1f} ms", {"start_ms": start, "end_ms": ends})]
    xa = decode_mono(src, sa.start_time, seconds)
    xb = decode_mono(out, sb.start_time, seconds)
    ea, eb = envelope(xa), envelope(xb)
    n = min(len(ea), len(eb))
    span = int(PROBE_WINDOW_S * RATE / HOP)
    lags, corrs, skipped = [], [], 0
    starts = np.linspace(0, max(n - span, 0), PROBE_POINTS).astype(int)
    for s in starts:
        wa, wb = ea[s:s + span], eb[s:s + span]
        voiced = (to_db(wb) > VOICE_FLOOR_DB).mean()
        if len(wa) < span or voiced < 0.2:
            skipped += 1
            continue
        lag, corr = best_lag(wa, wb, max_lag=int(0.2 * RATE / HOP))
        lags.append(lag * HOP / RATE * 1000)
        corrs.append(corr)
    if not lags:
        checks.append(Check("voice lag at probe points", False, "no probe window contained voice"))
        return checks
    worst, spread = max(abs(x) for x in lags), max(lags) - min(lags)
    checks.append(Check("voice aligned with the original at every probe point",
                        worst <= MAX_LAG_MS and min(corrs) >= MIN_CORRELATION,
                        f"lags ms {[round(x, 1) for x in lags]}, correlation {[round(c, 2) for c in corrs]}, "
                        f"{skipped} window(s) without voice skipped",
                        {"worst_lag_ms": worst, "min_correlation": min(corrs)}))
    checks.append(Check("no drift across the file", spread <= MAX_LAG_SPREAD_MS, f"lag spread {spread:.1f} ms",
                        {"lag_spread_ms": spread}))
    return checks


def aligned_pair(ref: Path, other: Path):
    """Both first audio streams as mono 16 kHz on the container timeline, cut to the same length."""
    ra, rb = probe(ref).audio[0], probe(other).audio[0]
    xa, xb = decode_mono(ref, ra.start_time), decode_mono(other, rb.start_time)
    n = min(len(xa), len(xb))
    return xa[:n], xb[:n]


def energy_db(x: np.ndarray) -> float:
    return float(10 * np.log10(max(float((x.astype(np.float64) ** 2).sum()), 1e-12)))


def check_voice_kept(clean: Path, out: Path) -> List[Check]:
    """As-is scenario: the output is the original voice (nothing but music may be missing)."""
    xa, xb = aligned_pair(clean, out)
    snr = energy_db(xa) - energy_db(xa - xb)
    return [Check("output keeps the original voice", snr >= MIN_VOICE_SNR_DB,
                  f"signal-to-error {snr:.1f} dB (need {MIN_VOICE_SNR_DB:.0f})", {"voice_snr_db": snr})]


def sample_lag(a: np.ndarray, b: np.ndarray, window_s: float = 40.0, max_lag: int = 800) -> int:
    """k such that b[n + k] ~ a[n] (k < 0: b is a delayed copy of a), found on a mid-file window by FFT correlation."""
    mid = max(len(a) // 2 - int(window_s * RATE / 2), 0)
    seg = slice(mid, mid + int(window_s * RATE))
    x, y = a[seg].astype(np.float64), b[seg].astype(np.float64)
    c = np.fft.irfft(np.fft.rfft(x, 1 << 21) * np.conj(np.fft.rfft(y, 1 << 21)))
    lags = np.r_[np.arange(0, max_lag), np.arange(-max_lag, 0)]
    return int(lags[np.argmax(np.r_[c[:max_lag], c[-max_lag:]])])


def delayed(x: np.ndarray, d: int) -> np.ndarray:
    """x delayed by d samples (advanced when negative), zero-filled, same length."""
    y = np.zeros_like(x)
    if d >= 0:
        y[d:] = x[: len(x) - d]
    else:
        y[: len(x) + d] = x[-d:]
    return y


def check_music_gone(clean: Path, mixed: Path, out: Path, ignore=()) -> List[Check]:
    """With-music scenario: against the clean original, the voice returns and the injected music does not.

    The mixed video was re-encoded by ffmpeg, which shifts its audio by a few ms against the original; that shift
    belongs to the test fixture, not to the tool, so it is measured on the mixed file and taken out of the clean
    reference. (The tool's own sync is checked separately, output against mixed.)
    """
    xc, xo = aligned_pair(clean, out)
    _, xm = aligned_pair(clean, mixed)
    n = min(len(xc), len(xo), len(xm))
    xc, xo, xm = xc[:n].copy(), xo[:n].copy(), xm[:n].copy()
    for a, b in ignore:  # windows that hold something else on purpose (restored beeps)
        for x in (xc, xo, xm):
            x[int(a * RATE): int(b * RATE)] = 0
    fixture_lag = sample_lag(xc, xm)
    xc = delayed(xc, -fixture_lag)
    music = energy_db(xm - xc)
    residual = energy_db(xo - xc)
    voice_snr = energy_db(xc) - residual
    attenuation = music - residual
    return [
        Check("voice comes back close to the clean original", voice_snr >= MIN_VOICE_SNR_WITH_MUSIC_DB,
              f"signal-to-error {voice_snr:.1f} dB (need {MIN_VOICE_SNR_WITH_MUSIC_DB:.0f})", {"voice_snr_db": voice_snr}),
        Check("injected music is removed", attenuation >= MIN_MUSIC_ATTENUATION_DB,
              f"music {music - energy_db(xc):+.1f} dB re voice in the mix; error left in the output is "
              f"{attenuation:.1f} dB below it (need {MIN_MUSIC_ATTENUATION_DB:.0f})",
              {"music_attenuation_db": attenuation}),
        Check("fixture shift removed from the reference", abs(fixture_lag) < 800,
              f"mixed file sits {-fixture_lag / RATE * 1000:+.1f} ms from the original (ffmpeg re-encode, not the tool)"),
    ]


def make_music(path: Path, seconds: float, rate: int = 44100) -> None:
    """Deterministic synthetic music: chord progression (harmonic-rich notes), bass line and a kick/snare/hat beat."""
    import wave
    rng = np.random.default_rng(7)
    t = np.arange(int(seconds * rate)) / rate
    out = np.zeros((2, len(t)))
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # Am F C G
    bar = 2.0
    for i, chord in enumerate(chords * int(seconds / (bar * len(chords)) + 1)):
        s0, s1 = int(i * bar * rate), min(int((i + 1) * bar * rate), len(t))
        if s0 >= len(t):
            break
        tt = t[s0:s1] - t[s0]
        env = np.minimum(1.0, tt * 20) * np.exp(-tt * 0.8)
        for k, note in enumerate(chord):
            f = 440.0 * 2 ** ((note - 69) / 12)
            wave_ = sum(np.sin(2 * np.pi * f * h * tt) / h for h in range(1, 7))
            out[k % 2, s0:s1] += 0.12 * wave_ * env
            out[(k + 1) % 2, s0:s1] += 0.06 * wave_ * env
        bass = np.sin(2 * np.pi * (440.0 * 2 ** ((chord[0] - 12 - 69) / 12)) * tt) * env
        out[:, s0:s1] += 0.25 * bass
    beat = 0.5  # 120 bpm
    for i in range(int(seconds / beat)):
        s0 = int(i * beat * rate)
        n = min(int(0.18 * rate), len(t) - s0)
        if n <= 0:
            break
        tt = np.arange(n) / rate
        if i % 2 == 0:
            hit = np.sin(2 * np.pi * (110 * np.exp(-tt * 18)) * tt * 4) * np.exp(-tt * 22)  # kick
        else:
            hit = rng.standard_normal(n) * np.exp(-tt * 30) * 0.5  # snare
        out[:, s0:s0 + n] += 0.5 * hit
        h0 = s0 + int(beat * rate / 2)
        m = min(int(0.04 * rate), len(t) - h0)
        if m > 0:
            out[:, h0:h0 + m] += 0.12 * rng.standard_normal(m) * np.exp(-np.arange(m) / rate * 120)
    out /= max(np.abs(out).max(), 1e-9)
    pcm = (out.T * 0.8 * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def beep_times(seconds: float) -> List[float]:
    return [float(t) for t in np.arange(BEEP_FIRST, seconds - 1.0, BEEP_PERIOD)]


def make_beeps(path: Path, seconds: float, rate: int = 44100) -> None:
    import wave
    x = np.zeros(int(seconds * rate))
    for t0 in beep_times(seconds):
        a = int(t0 * rate)
        tt = np.arange(int(BEEP_SECONDS * rate)) / rate
        x[a:a + len(tt)] += BEEP_LEVEL * np.sin(2 * np.pi * BEEP_HZ * tt)
    pcm = np.repeat((x * 32767).astype("<i2")[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def make_mixed_video(sample: Path, dst: Path, workdir: Path, with_beeps: bool = False) -> None:
    """The sample with synthetic music (and optionally timer beeps) mixed into its audio (video copied)."""
    info = probe(sample).audio[0]
    seconds = (info.duration or 0) + 2
    music = workdir / "music.wav"
    make_music(music, seconds, info.sample_rate or 44100)
    xa = decode_mono(sample, 0.0)
    voice_rms = float(np.sqrt((xa.astype(np.float64) ** 2).mean()))
    xm = np.frombuffer(_run(["ffmpeg", "-nostdin", "-v", "error", "-i", music, "-ac", "1", "-ar", RATE, "-f", "f32le", "-"]).stdout, dtype=np.float32)
    music_rms = float(np.sqrt((xm.astype(np.float64) ** 2).mean()))
    gain = voice_rms / music_rms * 10 ** (MUSIC_LEVEL_DB / 20)
    inputs = ["-i", sample, "-i", music]
    graph = f"[1:a]volume={gain:.6f}[m];[0:a][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]"
    if with_beeps:
        beeps_wav = workdir / "beeps.wav"
        make_beeps(beeps_wav, seconds, info.sample_rate or 44100)
        inputs += ["-i", beeps_wav]
        graph = (f"[1:a]volume={gain:.6f}[m];[0:a][m][2:a]amix=inputs=3:duration=first:normalize=0,"
                 f"alimiter=limit=0.95[a]")
    proc = _run(["ffmpeg", "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex", graph,
                 "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-map_metadata", "0", dst],
                text=True)
    if proc.returncode:
        raise SystemExit(f"could not build the with-music video: {proc.stderr[-400:]}")


def run_tool(src: Path, out: Path, demucs_cmd: Optional[str], device: str, extra=()) -> float:
    """Run the real CLI on one file; returns wall-clock seconds."""
    args = [str(src), "--output-file", str(out), "--overwrite", "--device", device, *extra]
    if demucs_cmd:
        args += ["--demucs-cmd", demucs_cmd]
    t0 = time.time()
    code = cli.main(args)
    if code != 0:
        raise SystemExit(f"vocals-only exited with status {code}")
    return time.time() - t0


def band_energy(x: np.ndarray, hz: float, half_width: float = 100.0) -> float:
    spec = np.abs(np.fft.rfft(x.astype(np.float64))) ** 2
    freqs = np.fft.rfftfreq(len(x), 1 / RATE)
    return float(spec[np.abs(freqs - hz) <= half_width].sum())


def check_beeps_back(mixed: Path, out: Path) -> List[Check]:
    xm = decode_mono(mixed, probe(mixed).audio[0].start_time)
    xo = decode_mono(out, probe(out).audio[0].start_time)
    seconds = len(xm) / RATE
    ratios = []
    for t0 in beep_times(seconds):
        a, b = int((t0 + 0.05) * RATE), int((t0 + BEEP_SECONDS - 0.05) * RATE)
        ratios.append(band_energy(xo[a:b], BEEP_HZ) / max(band_energy(xm[a:b], BEEP_HZ), 1e-12))
    return [Check("every timer beep is back in the output", bool(ratios) and min(ratios) >= MIN_BEEP_RETURN,
                  f"{len(ratios)} beeps; energy near {BEEP_HZ:.0f} Hz vs the mix: worst {min(ratios):.2f}, "
                  f"median {sorted(ratios)[len(ratios) // 2]:.2f} (need {MIN_BEEP_RETURN})" if ratios else "no beeps",
                  {"worst_beep_ratio": min(ratios) if ratios else 0.0})]


def structural_and_sync(reference: Path, source_of_video: Path, out: Path) -> List[Check]:
    return (check_structure(source_of_video, out) + [check_integrity(out)] + check_sync(reference, out, None))


def scenario_as_is(sample: Path, work: Path, demucs_cmd, device):
    out = work / "as-is-vocals.mp4"
    secs = run_tool(sample, out, demucs_cmd, device)
    return secs, structural_and_sync(sample, sample, out) + check_voice_kept(sample, out)


def scenario_with_music(sample: Path, work: Path, demucs_cmd, device):
    mixed = work / "with-music.mp4"
    make_mixed_video(sample, mixed, work)
    out = work / "with-music-vocals.mp4"
    secs = run_tool(mixed, out, demucs_cmd, device)
    # structure and sync: the tool must preserve what it was given (the mixed file); voice and music: judged
    # against the CLEAN original.
    checks = structural_and_sync(mixed, mixed, out) + check_music_gone(sample, mixed, out)
    return secs, checks


def scenario_with_beeps(sample: Path, work: Path, demucs_cmd, device):
    mixed = work / "with-beeps.mp4"
    make_mixed_video(sample, mixed, work, with_beeps=True)
    out = work / "with-beeps-vocals.mp4"
    secs = run_tool(mixed, out, demucs_cmd, device)  # no beep option: the tool must notice the timer itself
    seconds = probe(mixed).audio[0].duration or 0
    ignore = [(t, t + BEEP_SECONDS + 0.1) for t in beep_times(seconds)]
    checks = (structural_and_sync(mixed, mixed, out) + check_beeps_back(mixed, out)
              + check_music_gone(sample, mixed, out, ignore))
    return secs, checks


def check_only_beeps_silence(clean: Path, out: Path) -> List[Check]:
    xc, xo = aligned_pair(clean, out)
    n = min(len(xc), len(xo))
    xo = xo[:n].copy()
    for t0 in beep_times(n / RATE):
        xo[int((t0 - 0.1) * RATE): int((t0 + BEEP_SECONDS + 0.2) * RATE)] = 0
    rel = energy_db(xo) - energy_db(xc[:n])
    return [Check("nothing but the beeps is left", rel <= MAX_OUTSIDE_BEEPS_DB,
                  f"energy outside the beeps is {rel:.1f} dB re the voice (need at most {MAX_OUTSIDE_BEEPS_DB:.0f})",
                  {"outside_beeps_db": rel})]


def scenario_only_beeps(sample: Path, work: Path, demucs_cmd, device):
    mixed = work / "with-beeps.mp4"
    if not mixed.exists():
        make_mixed_video(sample, mixed, work, with_beeps=True)
    out = work / "only-beeps.mp4"
    secs = run_tool(mixed, out, demucs_cmd, device, extra=("--only-beeps",))
    checks = (structural_and_sync_no_voice(mixed, out) + check_beeps_back(mixed, out)
              + check_only_beeps_silence(sample, out))
    return secs, checks


def structural_and_sync_no_voice(source: Path, out: Path) -> List[Check]:
    """Structure, integrity and the audio start/end positions (there is no voice to line up in a beeps-only result)."""
    return check_structure(source, out) + [check_integrity(out)] + check_sync(source, out, None)[:1]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE)
    p.add_argument("--out", type=Path, help="folder for the transformed videos (default: a temp folder, kept)")
    p.add_argument("--excerpt", type=float, help="only use the first N seconds of the sample (quick check, not the gate)")
    p.add_argument("--demucs-cmd", default=os.environ.get("VOCALS_ONLY_DEMUCS_CMD"))
    p.add_argument("--device", default="auto")
    p.add_argument("--report", type=Path, help="write the JSON report here")
    args = p.parse_args(argv)

    if not args.sample.is_file():
        print(f"sample not found: {args.sample}", file=sys.stderr)
        return 2
    work = args.out or Path(tempfile.mkdtemp(prefix="vocals-validation-"))
    work.mkdir(parents=True, exist_ok=True)
    sample = args.sample
    if args.excerpt:
        sample = work / "excerpt.mp4"
        _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", args.sample, "-t", args.excerpt, "-c", "copy", sample])

    report, ok = {}, True
    for name, scenario in (("as-is", scenario_as_is), ("with-music", scenario_with_music),
                           ("with-beeps", scenario_with_beeps), ("only-beeps", scenario_only_beeps)):
        print(f"\n== {name} ==")
        secs, checks = scenario(sample, work, args.demucs_cmd, args.device)
        width = max(len(c.name) for c in checks)
        for c in checks:
            print(f"{'PASS' if c.ok else 'FAIL'}  {c.name.ljust(width)}  {c.detail}")
        audio = probe(sample).audio[0].duration or 0
        print(f"processed {audio:.0f} s of audio in {secs:.0f} s")
        report[name] = {"elapsed_s": secs, "checks": [asdict(c) for c in checks]}
        ok &= all(c.ok for c in checks)
    print(f"\n{'ALL CHECKS PASSED' if ok else 'VALIDATION FAILED'}  (files in {work})")
    if args.report:
        args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
