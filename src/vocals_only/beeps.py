"""Timer beeps: finding them in the original audio and putting them back, isolated from the music, into the vocals.

Demucs removes a beep because it is not a voice. A beep here is a loud, almost pure tone of 0.1-3 s that recurs at one
pitch (a workout timer). Working on two same-length 44.1 kHz stereo 16-bit WAVs (the original and its vocals), nothing
can move: the vocals only get a narrow band of the original added during each beep.

numpy is needed and is imported lazily, so the rest of the tool stays standard-library only.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .errors import ProcessingError

# --- thresholds (one place; tuned on real files, see design.md) --------------------------------------------------
RATE = 44100
NFFT = 2048
HOP = 512
MIN_HZ, MAX_HZ = 300.0, 8000.0
PURITY = 0.6  # share of a frame's energy in the strongest bin and its two neighbours each side
MIN_RMS = 0.02  # full scale = 1.0
MIN_BEEP_S, MAX_BEEP_S = 0.1, 3.0
MERGE_GAP_S = 0.06  # two parts of one beep, interrupted by louder sound
PITCH_TOL = 0.03  # same pitch: within 3 %
MIN_RECUR = 3  # a tone seen fewer times is not a beep
CLEAR_COUNT = 5
CLEAR_MIN_S = 0.15
CLEAR_MIN_RMS = 0.07  # 0.1 missed a timer at half volume; below 0.07 the weak list fills with music
CLEAR_REGULAR = 0.4  # on-grid beeps as a share of the pitch's beeps (some timers also chime at odd times)
GRID_MIN_S, GRID_MAX_S, GRID_TOL_S = 5.0, 120.0, 0.05
BAND_HZ = 60.0  # half-width of the band taken from the original
FADE_S = 0.01
CONTEXT_S = 0.05  # extra audio around a beep while filtering, cropped afterwards
VOCALS_DROP_DB = 10.0  # the separation removed the beep: its band in the vocals is at least this far below
BLOCK_FRAMES = 4096  # STFT frames per block (about 47 s): memory does not grow with the video length

BEEPLIKE_SHARE = 0.7  # a pitch is beep-like only if this share of its tones is loud and long (voices/music are not)

# --- the vote: independent mechanisms that each say "this pitch is a timer"; none is required on its own ----------
VOTES_CLEAR = 4  # of 5 voters agreeing ...
MIN_TIMER_HZ = 550.0  # timer beeps sit above this (real ones: 587-1000 Hz); lower is most likely music, so only a strict grid keeps it
# a person can react to a group of beeps (3-5, a countdown) about every 30 s; interval (Tabata) timers beep every 10 s, 3.3 groups per 30 s
GROUP_GAP_S = 3.0  # beeps closer than this make one group
MAX_GROUPS_PER_30S, MIN_GROUPS_ALLOWED = 4.0, 12  # more groups than this is not a timer (the floor spares short videos)
MAX_GROUP_SIZE = 8  # median beeps per group at most (a long run of tones is music or a siren)
VOTES_MIN_TONES = 12  # ... and this many tones, for a clear timer that has no strict time grid (real ones: 25-400)
TONE_HZ = 3.0  # a synthesised tone does not wobble: tones within this of the group's pitch ...
TONE_SHARE = 0.8  # ... at least this share of them (voice and music drift 7-20 Hz from tone to tone)
LEVEL_SPREAD = 0.25  # steady level: robust spread (1.4826 MAD / median) of the tones' RMS at most this
SLICES, MIN_SLICES = 10, 3  # spread over the video: tones in at least 3 of 10 equal slices
IOI_MERGE_S, IOI_TOL, IOI_SHARE = 1.5, 0.10, 0.5  # loose rhythm: intervals within 10 % of the median (or 2-3 x it)

CLEAR, WEAK, NONE = "clear", "weak", "none"


@dataclass
class Beep:
    start: float  # seconds
    end: float
    pitch: float  # Hz
    rms: float

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class Assessment:
    verdict: str  # CLEAR, WEAK or NONE
    pitch: float = 0.0
    count: int = 0
    beeps: List[Beep] = field(default_factory=list)  # the cluster the verdict is about
    recurring: List[Beep] = field(default_factory=list)  # every beep whose pitch recurs (what a forced run restores)
    votes: int = 0  # how many of the five mechanisms agreed on the winning pitch


@dataclass
class RestoreReport:
    restored: List[Beep] = field(default_factory=list)
    rejected: int = 0  # candidates the separation had already kept (or that were silent)

    @property
    def pitch(self) -> float:
        pitches = sorted(b.pitch for b in self.restored)
        return pitches[len(pitches) // 2] if pitches else 0.0


def available() -> bool:
    try:
        import numpy  # noqa: F401
    except ImportError:
        return False
    return True


def require_numpy():
    try:
        import numpy
    except ImportError as exc:
        raise ProcessingError(
            "keeping beeps needs numpy, which is not installed (pip install numpy, or pip install \".[separation]\")"
        ) from exc
    return numpy


# --- reading WAVs without loading them -----------------------------------------------------------------------------

def _data_chunk(path: Path) -> Tuple[int, int]:
    """(byte offset, frame count) of the 16-bit stereo PCM data in a WAV, whatever chunks precede it."""
    size = path.stat().st_size
    with open(path, "rb") as f:
        head = f.read(12)
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise ProcessingError(f"{path.name} is not a WAV file")
        while True:
            chunk = f.read(8)
            if len(chunk) < 8:
                raise ProcessingError(f"{path.name} has no audio data")
            ident, length = struct.unpack("<4sI", chunk)
            if ident == b"data":
                offset = f.tell()
                length = min(length, size - offset)
                return offset, length // 4
            f.seek(length + (length & 1), 1)


def _open(path: Path, writable: bool = False):
    np = require_numpy()
    offset, frames = _data_chunk(path)
    if frames == 0:
        return np.zeros((0, 2), dtype="<i2")
    return np.memmap(path, dtype="<i2", mode="r+" if writable else "r", offset=offset, shape=(frames, 2))


# --- finding candidates ---------------------------------------------------------------------------------------------

def find_candidates(samples) -> List[Beep]:
    """Loud, almost pure tones of 0.1-3 s in a (frames, 2) int16 array, whatever their pitch."""
    np = require_numpy()
    total = len(samples)
    n_frames = (total - NFFT) // HOP + 1
    if n_frames <= 0:
        return []
    freqs = np.fft.rfftfreq(NFFT, 1 / RATE)
    lo = int(np.searchsorted(freqs, MIN_HZ))
    hi = int(np.searchsorted(freqs, MAX_HZ))
    window = np.hanning(NFFT).astype(np.float32)
    ok = np.zeros(n_frames, dtype=bool)
    peak = np.zeros(n_frames, dtype=np.int32)
    fpeak = np.zeros(n_frames, dtype=np.float64)  # peak frequency refined below one bin (parabola on the log power)
    level = np.zeros(n_frames, dtype=np.float32)
    for first in range(0, n_frames, BLOCK_FRAMES):
        count = min(BLOCK_FRAMES, n_frames - first)
        a = first * HOP
        block = samples[a: a + (count - 1) * HOP + NFFT].astype(np.float32).mean(axis=1) / 32768.0
        frames = np.lib.stride_tricks.sliding_window_view(block, NFFT)[::HOP][:count]
        rms = np.sqrt((frames ** 2).mean(axis=1))
        power = np.abs(np.fft.rfft(frames * window, axis=1)) ** 2
        cum = np.cumsum(power, axis=1)
        k = lo + power[:, lo:hi].argmax(axis=1)
        rows = np.arange(count)
        purity = (cum[rows, k + 2] - cum[rows, k - 3]) / (cum[:, -1] + 1e-12)
        la, lb, lc = (np.log(power[rows, k + d] + 1e-20) for d in (-1, 0, 1))
        denom = la - 2 * lb + lc
        delta = np.where(denom < -1e-9, 0.5 * (la - lc) / np.where(denom < -1e-9, denom, -1.0), 0.0)
        sl = slice(first, first + count)
        ok[sl] = (purity >= PURITY) & (rms >= MIN_RMS)
        peak[sl] = k
        fpeak[sl] = (k + np.clip(delta, -1.0, 1.0)) * (RATE / NFFT)
        level[sl] = rms
    return _runs(ok, peak, level, freqs, fpeak)


def _runs(ok, peak, level, freqs, fpeak) -> List[Beep]:
    np = require_numpy()
    runs: List[List[int]] = []  # first, last frame
    for i in np.flatnonzero(ok):
        i = int(i)
        if runs and runs[-1][1] == i - 1 and abs(int(peak[i]) - int(peak[runs[-1][1]])) <= 2:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    gap = int(np.ceil(MERGE_GAP_S * RATE / HOP))
    merged: List[List[int]] = []
    for run in runs:
        if merged:
            prev = merged[-1]
            f_prev, f_run = freqs[peak[prev[0]]], freqs[peak[run[0]]]
            if run[0] - prev[1] - 1 <= gap and abs(f_run - f_prev) / f_prev <= PITCH_TOL:
                prev[1] = run[1]
                continue
        merged.append(run)
    beeps: List[Beep] = []
    pad = (NFFT / 4) / RATE
    for first, last in merged:
        start = (first * HOP + NFFT / 2 - HOP / 2) / RATE - pad
        end = (last * HOP + NFFT / 2 + HOP / 2) / RATE + pad
        if not MIN_BEEP_S <= end - start <= MAX_BEEP_S:
            continue
        pitch = float(np.median(fpeak[first: last + 1]))
        beeps.append(Beep(max(start, 0.0), end, pitch, float(level[first: last + 1].mean())))
    return beeps


# --- judging -------------------------------------------------------------------------------------------------------

def cluster_by_pitch(beeps: Sequence[Beep]) -> List[List[Beep]]:
    """Groups of beeps within PITCH_TOL of each other (chained from the lowest pitch)."""
    groups: List[List[Beep]] = []
    for beep in sorted(beeps, key=lambda b: b.pitch):
        if groups and abs(beep.pitch - groups[-1][0].pitch) / groups[-1][0].pitch <= PITCH_TOL:
            groups[-1].append(beep)
        else:
            groups.append([beep])
    return groups


def regular_count(starts: Sequence[float]) -> int:
    """Most start times that sit on one regular grid (period 5-120 s, tolerance 50 ms)."""
    np = require_numpy()
    s = np.array(sorted(starts))[:300]
    if len(s) < 2:
        return 0
    diffs = np.diff(s)
    periods = set()
    for d in diffs:
        for m in range(1, 7):
            p = d / m
            if GRID_MIN_S <= p <= GRID_MAX_S:
                periods.add(round(p, 2))
    best = 0
    for p in periods:
        for anchor in s:
            off = (s - anchor + p / 2) % p - p / 2
            best = max(best, int((np.abs(off) <= GRID_TOL_S).sum()))
        if best == len(s):
            break
    return best


def _strong(group: Sequence[Beep]) -> List[Beep]:
    return [b for b in group if b.duration >= CLEAR_MIN_S and b.rms >= CLEAR_MIN_RMS]


def rhythm_share(starts: Sequence[float]) -> float:
    """Share of the gaps between successive beeps that fit one interval (or 2-3 times it, a skipped beep).

    Human-timed workouts drop their beeps every 20 s give or take a second, which the strict grid of
    ``regular_count`` rejects; the gaps still cluster. Doubled detections (< 1.5 s apart) count once.
    """
    np = require_numpy()
    onsets: List[float] = []
    for t in sorted(starts):
        if not onsets or t - onsets[-1] > IOI_MERGE_S:
            onsets.append(t)
    if len(onsets) < 4:
        return 0.0
    gaps = np.diff(onsets)
    median = float(np.median(gaps))
    fit = 0
    for g in gaps:
        k = max(1, round(g / median))
        if k <= 3 and abs(g - k * median) <= IOI_TOL * median * k:
            fit += 1
    return fit / len(gaps)


def _robust_spread(values) -> float:
    """1.4826 * MAD / median: a spread that a few outliers (a beep under speech) do not inflate."""
    np = require_numpy()
    v = np.asarray(values, dtype=float)
    med = float(np.median(v))
    return float(1.4826 * np.median(np.abs(v - med)) / med) if med > 0 else float("inf")


def on_grid(group: Sequence[Beep]) -> bool:
    """The strict test: 5+ strong tones on one regular time grid, at least 40 % of the pitch's tones."""
    starts = [b.start for b in _strong(group)]
    if len(starts) < CLEAR_COUNT:
        return False
    n = regular_count(starts)
    return n >= CLEAR_COUNT and n >= CLEAR_REGULAR * len(group)


def group_sizes(starts: Sequence[float]) -> List[int]:
    """Beeps per group, a group being beeps less than GROUP_GAP_S apart (a countdown of 3-5 beeps is one group)."""
    sizes: List[int] = []
    last = None
    for t in sorted(starts):
        if last is None or t - last > GROUP_GAP_S:
            sizes.append(0)
        sizes[-1] += 1
        last = t
    return sizes


def attention_plausible(group: Sequence[Beep], duration: float) -> bool:
    """Could a person be asked to attend to this many beeps? At most about one group per 30 s, of a few beeps."""
    np = require_numpy()
    sizes = group_sizes([b.start for b in group])
    allowed = max(MIN_GROUPS_ALLOWED, MAX_GROUPS_PER_30S * duration / 30.0)
    return len(sizes) <= allowed and float(np.median(sizes)) <= MAX_GROUP_SIZE


def votes(group: Sequence[Beep], duration: float) -> Dict[str, bool]:
    """The five independent opinions on whether one pitch's tones are a workout timer.

    pure     most tones are loud and long (not the short, quiet tones of voice and music)
    tonal    most tones sit within a few Hz of one pitch (a synthesised tone does not drift; voices do)
    steady   the tones' level is nearly constant (a timer plays one sample at one volume)
    spread   the tones turn up through the video, not in one passage
    rhythm   the beeps follow a strict time grid, or at least a loose repeating interval
    """
    np = require_numpy()
    pitches = np.array([b.pitch for b in group])
    near = np.abs(pitches - np.median(pitches)) <= TONE_HZ
    slices = {min(SLICES - 1, int(b.start / duration * SLICES)) for b in group} if duration > 0 else set()
    strong = _strong(group)
    starts = [b.start for b in strong] or [b.start for b in group]
    return {
        "pure": len(strong) >= BEEPLIKE_SHARE * len(group),
        "tonal": float(near.mean()) >= TONE_SHARE,
        "steady": _robust_spread([b.rms for b in group]) <= LEVEL_SPREAD,
        "spread": len(slices) >= MIN_SLICES,
        "rhythm": on_grid(group) or rhythm_share(starts) >= IOI_SHARE,
    }


def assess(candidates: Sequence[Beep], duration: Optional[float] = None) -> Assessment:
    """clear / weak / none for a stream, from its candidate tones alone (the vocals do not exist yet).

    A pitch is eligible when it recurs (3+ tones within 3 %) and most of its tones are loud and long (voice and music
    are not): that is the ``pure`` vote, a precondition. Every eligible pitch is then put to the five ``votes``: a
    clear timer is one with a strict time grid, or with 4 of 5 votes, 12+ tones and a pitch of 550 Hz or more (lower is most likely music); a pitch with more beeps than a person can attend to (over about 4 groups per 30 s) is at most weak; anything else eligible is weak. No other single mechanism decides, so a
    timer that is loose in time (a beep after each exercise) is found, and music at the same pitch (drifting,
    uneven) is not.
    """
    np = require_numpy()
    if duration is None:
        duration = max((b.end for b in candidates), default=0.0)
    best = Assessment(NONE)
    recurring: List[Beep] = []
    for group in cluster_by_pitch(candidates):
        strong = _strong(group)
        if not (len(group) >= MIN_RECUR and len(strong) >= MIN_RECUR and len(strong) >= BEEPLIKE_SHARE * len(group)):
            continue
        recurring.extend(group)
        yes = sum(votes(group, duration).values())
        pitch = float(np.median([b.pitch for b in group]))
        voted = yes >= VOTES_CLEAR and len(group) >= VOTES_MIN_TONES and pitch >= MIN_TIMER_HZ
        plausible = attention_plausible(group, duration)
        verdict = CLEAR if (voted or on_grid(group)) and plausible else WEAK
        rank = (verdict == CLEAR, yes, len(group))
        if best.verdict == NONE or rank > (best.verdict == CLEAR, best.votes, best.count):
            pitches = sorted(b.pitch for b in group)
            best = Assessment(verdict, pitches[len(pitches) // 2], len(group), list(group), votes=yes)
    best.recurring = recurring
    return best


def assess_wav(original: Path) -> Assessment:
    samples = _open(original)
    return assess(find_candidates(samples), len(samples) / RATE)


# --- putting beeps back --------------------------------------------------------------------------------------------

def _band_energy(np, x, rate: int, pitch: float) -> float:
    spectrum = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), 1 / rate)
    return float(spectrum[np.abs(freqs - pitch) <= BAND_HZ].sum())


def write_silence(path: Path, frames: int) -> None:
    """An all-zero 44.1 kHz stereo 16-bit WAV of exactly ``frames`` frames (the base of a beeps-only stream)."""
    import wave

    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        left = frames
        while left > 0:
            n = min(left, 1 << 18)
            w.writeframes(b"\x00" * 4 * n)
            left -= n


def restore(original: Path, vocals: Path, beeps: Sequence[Beep], check_vocals: bool = True) -> RestoreReport:
    """Add each beep's narrow band from the original to the vocals (in place).

    With ``check_vocals`` (the default) a beep whose band the vocals already hold is skipped; a beeps-only base is
    silent, so that test is off there.
    """
    np = require_numpy()
    src = _open(original)
    dst = _open(vocals, writable=True)
    total = min(len(src), len(dst))
    report = RestoreReport()
    ctx = int(CONTEXT_S * RATE)
    fade = max(1, int(FADE_S * RATE))
    for beep in beeps:
        a = max(0, int(beep.start * RATE))
        b = min(total, int(beep.end * RATE))
        if b - a < 2 * fade:
            report.rejected += 1
            continue
        mono_o = src[a:b].astype(np.float64).mean(axis=1)
        mono_v = dst[a:b].astype(np.float64).mean(axis=1)
        e_o, e_v = _band_energy(np, mono_o, RATE, beep.pitch), _band_energy(np, mono_v, RATE, beep.pitch)
        if e_o <= 0 or (check_vocals and e_v > e_o * 10 ** (-VOCALS_DROP_DB / 10)):
            report.rejected += 1
            continue
        w0, w1 = max(0, a - ctx), min(total, b + ctx)
        seg = src[w0:w1].astype(np.float64)
        freqs = np.fft.rfftfreq(len(seg), 1 / RATE)
        mask = (np.abs(freqs - beep.pitch) <= BAND_HZ).astype(np.float64)
        tone = np.fft.irfft(np.fft.rfft(seg, axis=0) * mask[:, None], n=len(seg), axis=0)[a - w0: a - w0 + (b - a)]
        gain = np.ones(b - a)
        ramp = np.linspace(0.0, 1.0, fade)
        gain[:fade] = ramp
        gain[-fade:] = ramp[::-1]
        mixed = dst[a:b].astype(np.float64) + tone * gain[:, None]
        dst[a:b] = np.clip(np.rint(mixed), -32768, 32767).astype("<i2")
        report.restored.append(beep)
    dst.flush()
    del dst
    return report
