"""Turning one video file into a vocals-only video, in sync with the original."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from . import beeps
from .codecs import audio_encoder, faststart_args, unsignalled_delay
from .errors import ProcessingError
from .probe import AudioStream, MediaInfo, probe
from .segments import (
    CHANNELS, RATE, Segment, cut_wav, join_wavs, plan_segments, wav_frames,
)
from .tools import Tools, run

Log = Callable[[str], None]

#: Scratch space wanted, as a multiple of the audio's size as 44.1 kHz stereo 16-bit PCM
#: (extracted copy, segment copies, Demucs output, normalised vocals, final vocals).
SCRATCH_FACTOR = 5
#: Slack for the post-mux duration check, in audio frames (AAC frame = 1024 samples, MP3 = 1152).
SYNC_TOLERANCE_FRAMES = 1152


@dataclass
class Options:
    model: str = "htdemucs"
    segment_minutes: float = 30.0
    overwrite: bool = False
    #: Beep keeping: None = judge each stream and keep on a clear pattern, True = always, False = never.
    keep_beeps: Optional[bool] = None
    #: Write only the timer beeps (no vocals, no separation).
    only_beeps: bool = False


@dataclass
class BeepWarning:
    """Weak signs of timer beeps in a file: not kept, reported at the end of the run."""
    source: Path
    pitch: float
    count: int


def _scratch_check(info: MediaInfo, scratch: Path) -> None:
    durations = [s.duration for s in info.audio if s.duration] or ([info.format_duration] if info.format_duration else [])
    if not durations:
        return
    needed = max(durations) * RATE * CHANNELS * 2 * SCRATCH_FACTOR
    free = shutil.disk_usage(scratch).free
    if free < needed:
        raise ProcessingError(
            f"not enough free disk space for temporary files: need about {needed / 1e9:.1f} GB, "
            f"{free / 1e9:.1f} GB free in {scratch} (set TMPDIR/TEMP to a bigger drive)"
        )


def extract_wav(tools: Tools, source: Path, stream: AudioStream, dst: Path) -> int:
    """Decode one audio stream, losslessly, to 44.1 kHz stereo 16-bit WAV. Returns its length in samples."""
    run(
        [tools.ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(source), "-map", f"0:a:{stream.position}",
         "-vn", "-sn", "-dn", "-c:a", "pcm_s16le", "-ar", str(RATE), "-ac", str(CHANNELS), str(dst)],
        what=f"extracting audio stream {stream.position}",
    )
    return wav_frames(dst)


def separate_vocals(tools: Tools, model: str, wav_in: Path, workdir: Path) -> Path:
    """Run Demucs for the vocal stem of one WAV; returns the path of the vocals file it wrote."""
    out = workdir / "demucs-out"
    out.mkdir(exist_ok=True)
    run(
        [*tools.demucs.argv, "-n", model, "-d", tools.device, "--two-stems=vocals", "-o", str(out), str(wav_in)],
        what=f"Demucs on {wav_in.name}",
    )
    produced = sorted(out.glob(f"*/{wav_in.stem}/vocals.wav"))
    if not produced:
        raise ProcessingError(f"Demucs finished but wrote no vocals file for {wav_in.name}")
    vocals = produced[0]
    for leftover in vocals.parent.glob("no_vocals.*"):
        leftover.unlink()
    return vocals


def _normalize(tools: Tools, src: Path, dst: Path) -> None:
    """Whatever Demucs wrote -> 16-bit 44.1 kHz stereo PCM, the one format the splicing code handles."""
    run(
        [tools.ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(src), "-c:a", "pcm_s16le",
         "-ar", str(RATE), "-ac", str(CHANNELS), str(dst)],
        what="normalising separated audio",
    )


def separate_stream(
    tools: Tools, opts: Options, wav: Path, total: int, workdir: Path, log: Log, label: str
) -> Path:
    """Vocals for a whole extracted stream, exactly ``total`` samples long, via overlapping segments if long."""
    limit = max(1, int(opts.segment_minutes * 60 * RATE))
    plan: List[Segment] = plan_segments(total, limit)
    pieces: List[Path] = []
    for i, seg in enumerate(plan):
        part = f"{label} segment {i + 1}/{len(plan)}" if len(plan) > 1 else label
        log(f"separating {part}")
        if len(plan) == 1:
            seg_in = wav
        else:
            seg_in = workdir / f"{label}-seg{i:03d}.wav"
            cut_wav(wav, seg_in, seg.in_start, seg.in_end)
        raw = separate_vocals(tools, opts.model, seg_in, workdir)
        norm = workdir / f"{label}-seg{i:03d}-vocals.wav"
        _normalize(tools, raw, norm)
        shutil.rmtree(raw.parents[1], ignore_errors=True)
        if len(plan) > 1:
            seg_in.unlink()
            trimmed = workdir / f"{label}-seg{i:03d}-core.wav"
            cut_wav(norm, trimmed, seg.core_start - seg.in_start, seg.core_end - seg.in_start)
            norm.unlink()
            norm = trimmed
        pieces.append(norm)
    joined = workdir / f"{label}-vocals-44k.wav"
    join_wavs(pieces, joined)
    for piece in pieces:
        piece.unlink(missing_ok=True)
    return joined


def finalize_wav(tools: Tools, vocals: Path, stream: AudioStream, total: int, dst: Path, lead: int = 0) -> None:
    """Back to the stream's own sample rate and (up to stereo) channel count, exactly the original sample count.

    ``lead`` samples are cut from the start and not padded back: the encoder will put that much delay in front
    of the audio, so the result plays at the original time and ends within one encoder frame of the original.
    """
    rate = stream.sample_rate or RATE
    channels = min(stream.channels or CHANNELS, CHANNELS)
    count = round(total * rate / RATE)
    lead = min(lead, max(0, count - 1))
    run(
        [tools.ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(vocals),
         "-af", f"aresample={rate},apad=whole_len={count},atrim=start_sample={lead}:end_sample={count}",
         "-ar", str(rate), "-ac", str(channels), "-c:a", "pcm_s16le", str(dst)],
        what="matching separated audio to the original length",
    )


def _mux_command(
    tools: Tools, source: Path, info: MediaInfo, wavs: List[Path], dst: Path, with_subtitles: bool
) -> List[str]:
    cmd = [tools.ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(source)]
    for stream, wav in zip(info.audio, wavs):
        # ffmpeg shifts the source so its container start becomes 0, so the offset is relative to that start.
        offset = stream.start_time - info.start_time
        if abs(offset) >= 0.0005:
            cmd += ["-itsoffset", f"{offset:.6f}"]
        cmd += ["-i", str(wav)]
    cmd += ["-map", "0:v?"]
    if with_subtitles:
        cmd += ["-map", "0:s?", "-map", "0:t?"]
    for i in range(len(wavs)):
        cmd += ["-map", f"{i + 1}:a:0"]
    cmd += ["-map_metadata", "0", "-map_chapters", "0", "-c:v", "copy"]
    if with_subtitles:
        cmd += ["-c:s", "copy", "-c:t", "copy"]
    cmd += audio_encoder(dst.suffix)
    for i, stream in enumerate(info.audio):
        for key, value in stream.tags.items():
            cmd += [f"-metadata:s:a:{i}", f"{key}={value}"]
        cmd += [f"-disposition:a:{i}", "default" if stream.default else "0"]
    cmd += faststart_args(dst.suffix)
    cmd.append(str(dst))
    return cmd


def mux(tools: Tools, source: Path, info: MediaInfo, wavs: List[Path], dst: Path, log: Log) -> None:
    try:
        run(_mux_command(tools, source, info, wavs, dst, with_subtitles=True), what="writing the output video")
    except ProcessingError:
        if not info.has_subtitles:
            raise
        log("warning: subtitles could not be kept in this container; writing the video without them")
        dst.unlink(missing_ok=True)
        run(_mux_command(tools, source, info, wavs, dst, with_subtitles=False), what="writing the output video")


_TIME = re.compile(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)")


def decoded_length(tools: Tools, path: Path, position: int) -> float:
    """Where the decoded audio of one stream ends, in seconds on the container timeline (MKV only declares a rounded length)."""
    proc = run(
        [tools.ffmpeg, "-nostdin", "-v", "info", "-stats", "-i", str(path), "-map", f"0:a:{position}",
         "-vn", "-f", "null", "-"],
        what=f"measuring the audio length of {path.name}",
    )
    found = _TIME.findall(proc.stderr or "")
    if not found:
        raise ProcessingError(f"could not measure the audio length of {path.name}")
    h, m, s = found[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def verify_sync(
    original: MediaInfo, produced: MediaInfo, decoded: Optional[List[float]] = None,
    produced_decoded: Optional[List[float]] = None,
) -> None:
    """Fail unless every audio stream still starts and ends where it did, to within one audio frame.

    Positions are relative to each container's own start (the video's start), so the audio/video relationship is
    what is compared. The end is checked against the length of the audio actually decoded from the original
    (``decoded``, seconds per stream): the length a container declares can be off by several frames, but the
    decoded sample count is what is heard. Encoder priming and padding move a stream's reported start and length
    by up to a frame, hence the tolerance.
    """
    if len(produced.audio) != len(original.audio):
        raise ProcessingError(
            f"output has {len(produced.audio)} audio streams, the original {len(original.audio)}"
        )
    for i, (before, after) in enumerate(zip(original.audio, produced.audio)):
        tolerance = SYNC_TOLERANCE_FRAMES / (before.sample_rate or RATE) + 0.002
        before_start = before.start_time - original.start_time
        after_start = after.start_time - produced.start_time
        start_error = abs(after_start - before_start)
        if start_error > tolerance:
            raise ProcessingError(
                f"audio stream {before.position}: start differs from the original by {start_error * 1000:.1f} ms "
                f"(allowed {tolerance * 1000:.1f} ms)"
            )
        expected = decoded[i] if decoded is not None else before.duration
        got = produced_decoded[i] if produced_decoded is not None else after.duration
        if expected is not None and got is not None:
            end_error = abs((after_start + got) - (before_start + expected))
            if end_error > tolerance:
                raise ProcessingError(
                    f"audio stream {before.position}: end differs from the original by {end_error * 1000:.1f} ms "
                    f"(allowed {tolerance * 1000:.1f} ms)"
                )


def _beep_plan(wav: Path, opts: Options, source: Path, label: str, log: Log,
               warnings: Optional[List[BeepWarning]]) -> Optional[List[beeps.Beep]]:
    """Which beeps to put back into this stream's vocals (None: none), judged on the original audio."""
    if opts.keep_beeps is False:
        return None
    if opts.keep_beeps is None and not beeps.available():
        return None
    found = beeps.assess_wav(wav)
    if opts.keep_beeps:
        if not found.recurring:
            log(f"{label}: no timer beeps found")
            return None
        return found.recurring
    if found.verdict == beeps.CLEAR:
        log(f"{label}: timer beeps detected ({found.count} at {found.pitch:.0f} Hz); keeping them "
            f"(--no-keep-beeps turns this off)")
        return found.beeps
    if found.verdict == beeps.WEAK:
        log(f"{label}: possible timer beeps ({found.count} at {found.pitch:.0f} Hz), not kept")
        if warnings is not None:
            warnings.append(BeepWarning(source, found.pitch, found.count))
    return None


def _beeps_only_stream(tools: Tools, wav: Path, stream: AudioStream, total: int, workdir: Path, label: str,
                       log: Log, lead: int = 0) -> Tuple[Path, bool]:
    """The stream's final WAV holding only its beeps (silence elsewhere), and whether it has any."""
    found = beeps.assess_wav(wav)
    base = workdir / f"{label}-beeps-44k.wav"
    beeps.write_silence(base, total)
    # a clear timer is the beep; stray beep-like pitches (voice, music) are kept only when there is no clear timer
    wanted = found.beeps if found.verdict == beeps.CLEAR else found.recurring
    kept = beeps.restore(wav, base, wanted, check_vocals=False).restored if wanted else []
    if kept:
        log(f"audio stream {stream.position + 1}: kept {len(kept)} beeps at {beeps.RestoreReport(kept).pitch:.0f} Hz")
    else:
        log(f"audio stream {stream.position + 1}: no timer beeps found")
    final = workdir / f"{label}-final.wav"
    finalize_wav(tools, base, stream, total, final, lead)
    base.unlink()
    return final, bool(kept)


def process_file(source: Path, output: Path, tools: Tools, opts: Options, log: Log,
                 beep_warnings: Optional[List[BeepWarning]] = None) -> str:
    """Process one video. Returns ``"done"`` or ``"skipped"``; raises ProcessingError on failure.

    Weak signs of timer beeps are appended to ``beep_warnings`` (when given) for the caller to report.
    """
    if output.exists() and not opts.overwrite:
        log(f"skipped: {output} already exists (use --overwrite to replace it)")
        return "skipped"
    info = probe(tools.ffprobe, source)
    if not info.audio:
        log("skipped: no audio stream")
        return "skipped"
    for stream in info.audio:
        if stream.sample_rate <= 0 or stream.channels <= 0:
            raise ProcessingError(f"audio stream {stream.position} has no usable sample rate or channel count")

    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(f"{output.stem}.partial{output.suffix}")
    workdir = Path(tempfile.mkdtemp(prefix="vocals-only-"))
    try:
        _scratch_check(info, workdir)
        finals: List[Path] = []
        decoded: List[float] = []
        any_beeps = False
        lead = unsignalled_delay(output.suffix)
        for stream in info.audio:
            label = f"a{stream.position}"
            log(f"extracting audio stream {stream.position + 1}/{len(info.audio)}")
            wav = workdir / f"{label}.wav"
            total = extract_wav(tools, source, stream, wav)
            decoded.append(total / RATE)
            if opts.only_beeps:
                final, has_beeps = _beeps_only_stream(tools, wav, stream, total, workdir, label, log, lead)
                wav.unlink()
                any_beeps = any_beeps or has_beeps
                finals.append(final)
                continue
            plan = _beep_plan(wav, opts, source, f"audio stream {stream.position + 1}", log, beep_warnings)
            vocals = separate_stream(tools, opts, wav, total, workdir, log, label)
            if plan:
                report = beeps.restore(wav, vocals, plan)
                if report.restored:
                    log(f"kept {len(report.restored)} beeps at {report.pitch:.0f} Hz")
                else:
                    log("no beep needed restoring (the separation had kept them)")
            wav.unlink()
            final = workdir / f"{label}-final.wav"
            finalize_wav(tools, vocals, stream, total, final, lead)
            vocals.unlink()
            finals.append(final)
        if opts.only_beeps and not any_beeps:
            log("skipped: no timer beeps found")
            return "skipped"
        log("writing output video")
        mux(tools, source, info, finals, partial, log)
        made = probe(tools.ffprobe, partial)
        # ffmpeg's reported time is where the audio ends on the container timeline: take the start off for a length.
        measured = [
            decoded_length(tools, partial, i) - (a.start_time - made.start_time) for i, a in enumerate(made.audio)
        ]
        verify_sync(info, made, decoded, measured)
        os.replace(partial, output)
        return "done"
    finally:
        partial.unlink(missing_ok=True)
        shutil.rmtree(workdir, ignore_errors=True)
