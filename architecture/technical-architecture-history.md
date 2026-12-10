# Technical architecture history

Append-only. Each entry is a dated decision; the thematic result is in
[technical-architecture.md](technical-architecture.md). Never rewrite or reorder past entries.

### 2026-12-06 — Python package driving ffmpeg and Demucs as subprocesses

Python with the standard library only; separation through the Demucs CLI (`htdemucs`, `--two-stems=vocals`), media I/O
through ffmpeg/ffprobe. Same adapter pattern as DJTool. Rejected: in-process Demucs API (memory lifetime, Windows
encoding issues) and a non-Python implementation (Demucs is Python anyway).

### 2026-12-06 — Lossless WAV round trip with exact sample counts

Extract each audio stream to 44.1 kHz stereo 16-bit WAV, separate, convert back to the stream's own rate and pad/trim to
the original sample count, mux with the original start offset. Rejected: mixing stems in the audio domain.

### 2026-12-06 — Long audio in equal segments with trimmed overlap

Audio over a limit (default 30 minutes) is cut into N equal cores by sample count, each separated with a 2 s margin that is
trimmed, then joined without gap or overlap. Mirrors DJTool's equal-part splitting.

### 2026-12-06 — Atomic output and scratch handling

Mux to `<name>-vocals.partial<ext>` then rename; scratch in a per-file temp folder removed in `finally`; free-space check
at about 5x the PCM size before starting.

### 2026-12-06 — Verify on start and end positions

AAC priming and padding change a stream's reported start and length by up to a frame while the sound stays aligned.
After muxing, the output is probed and the file fails unless start and end are within 1152 samples plus 2 ms of the
original. Replaced an initial duration comparison that false-failed on correct output.

### 2026-12-06 — Dependency self-checks and the separation extra

Dependencies are verified before any file is touched (Demucs is run with `--help`). Installing Demucs alone gives an
environment that cannot start because it needs numpy without declaring it; the `separation` extra is `demucs` + `numpy`.

### 2026-12-06 — Device detection through Demucs's own Python

`auto` asks the PyTorch of the interpreter beside the Demucs launcher (or the current one for `-m demucs`) for cuda, mps
or cpu; failure means cpu; the chosen value is passed to Demucs with `-d`.

### 2026-12-06 — CUDA 12.8 PyTorch for the RTX 5080

The reference GPU (Blackwell, compute capability 12.0) needs PyTorch built for CUDA 12.8. The default Windows wheel is
CPU-only, and a torchaudio from a different build than torch fails to load, so both are installed together with
`--force-reinstall --no-deps` from the `cu128` index. Measured: 11 min of audio in about 30 s.

### 2026-12-06 — Fake Demucs for fast tests, real Demucs for validation

Regression tests use `tests/fixtures/fake_demucs.py` (pass-through). The real validation
(`scripts/validate_sample.py`) runs the real engine on the sample in two scenarios (`as-is`, `with-music`) and compares
waveforms and envelopes with numpy. The with-music file is re-encoded by ffmpeg, which shifts its audio about 5 ms; that
fixture shift is measured and removed from the reference. A missing Demucs fails the test instead of skipping it.

### 2026-12-06 — Architecture documents enforced by a checker

`scripts/check_architecture_docs.py` verifies the four documents and the per-change gate records, and runs inside the
test suite because the runtime has no confirmed pre-archive hook.

### 2026-12-07 — Audio offset is relative to the container start; end is checked against decoded length

Real files whose timeline starts late (container start 1.525 s) came out with the audio 1.5 s behind the video. ffmpeg
shifts the source input so its container start becomes 0, but `-itsoffset` on the audio WAV is not shifted, so the
absolute stream start was applied twice. The offset is now `stream.start_time - container start_time`. The sync check
compares positions relative to each container's own start, and checks the end against the length of the audio actually
decoded from the original (containers can declare a length that is several frames off, which also made five files
fail). A regression test builds a source with a late timeline.

### 2026-12-07 — Beep detection on the original, confirmed against the vocals, restored band-limited

`beeps.py` (numpy, imported lazily) finds candidate tones with an STFT purity test on the original 44.1 kHz WAV,
keeps pitches that recur at least three times and whose band energy is at least 10 dB lower in the vocals, then adds
the original band-passed to pitch +/- 60 Hz (faded) to the joined vocals before `finalize_wav`. Working on two WAVs of
identical length means nothing moves and the sync verification is unchanged; blocks of about 60 s keep memory flat.
A purity test alone is not enough: the real file shows voice and music fragments at 300-600 Hz pass it. Change:
`add-keep-beeps`.

### 2026-12-07 — Two-stage beep handling: assessment on the original, vocals test at restore

The verdict (clear, weak, none) is computed from the original WAV right after extraction because the vocals do not
exist yet; the vocals-band test moves to restore time so only sound the separation removed comes back. Weak verdicts
travel back to the batch loop as warnings printed after the summary. Without numpy the assessment is skipped with one
warning unless `--keep-beeps` is given, which exits 2. Change: `add-keep-beeps`.

### 2026-12-07 — Beep verdict thresholds set from the real library

Surveying 27 real videos showed the first thresholds were wrong: a percentage of starts on a grid let a 517 Hz music
pitch outrank the 991 Hz timer, and a bare "recurring pure tone" test flagged 22 of 26 files. The verdict now first
requires a *beep-like* pitch (3+ tones, at least 70 % of them 150 ms or longer with RMS at least 0.07), then calls it
clear when at least 5 strong tones lie on one regular grid (period 5-120 s, tolerance 50 ms) and are at least 40 % of the
pitch's tones, weak otherwise. Real timers had 14-61 tones on the grid; other pitches at most 7. Result on the library:
6 clear (4 distinct timers), 4 weak, 17 none. A forced run restores only beep-like pitches. Change: `add-keep-beeps`.

### 2026-12-07 — Sync check measures the written audio by decoding it

MKV declares no audio length, only a rounded DURATION tag ending on a packet boundary (23 ms too long on a real file, which with the
19 ms of the original made two files fail at 41-42 ms). The check now decodes each written audio stream to learn where it
ends, minus the stream's start offset. Change: `fix-sync-check-decoded-output`.

### 2026-12-07 — Beeps-only path: silent base plus the same restore, no Demucs

The mode writes an all-zero WAV of the original's exact length and restores beeps into it with the vocals test switched
off, so alignment, `finalize_wav`, the mux and the sync verification are shared with the vocals path. Dependency
checking skips Demucs and the device; output naming takes a per-mode suffix and own-output recognition accepts both
`-vocals` and `-beeps`. Change: `add-only-beeps-mode`.

### 2026-12-07 — Console output is code-page safe; one file can never stop the batch

A batch over 2005 files died at file 122 with `UnicodeEncodeError` printing a name containing an emoji to a cp1252
redirected stdout, before the per-file `try` (the progress line was printed outside it). Streams are now reconfigured
with `errors="backslashreplace"`, `_say` has its own fallback and never raises, and folder discovery uses `os.walk`
so an unreadable folder or entry is skipped. The per-file `except Exception` already isolates the rest.

### 2026-12-09 — AVI outputs cut the MP3 encoder delay from the audio

A batch over a real library failed 30 AVI files with "end differs by 30-48 ms" (the same 40 ms pattern as MKV, but a
real shift this time). Encoding a 1.000 s onset to MP3 in AVI and decoding it put the onset at 1.023 s: libmp3lame
writes 1105 samples of delay that a decoder only skips from a Xing/LAME header, which AVI does not carry, while the end is
also rounded up to a 1152-sample frame (up to 24 ms), so the total reached two frames. The final WAV of an `.avi`
output now has its first 1105 samples removed and is not padded back, so the sound lands on its original time and the
end stays within one frame. Other containers are unchanged (AAC and Opus signal their priming). Change: none
(bug fix found by a real batch; regression test `test_avi_mp3_output_is_not_delayed_by_encoder_priming`).

### 2026-12-09 — Beep verdict is a five-voter ballot over sub-bin pitches

Measured on real files: the timer tone is a pure 1000 Hz (pitch spread 0-3 Hz between beeps, level spread about 0.1,
77-95 % of its tones loud and long), while voice and music groups at the same pitch drift 7-22 Hz. FFT bins are 21.5 Hz
wide, so `find_candidates` now interpolates the peak on the log power of three bins (reported pitch 1000 Hz, not the
991 Hz bin centre). `assess` keeps the old beep-like gate as eligibility, then `votes` counts pure, tonal (80 % within
3 Hz), steady (robust level spread <= 0.25), spread (3 of 10 slices) and rhythm (strict grid or 50 % of gaps within 10 %
of one interval). Clear is a strict grid (old rule) or 4 votes with 12+ tones (two real files with 5-6 stray tones
reached 4 votes). `scripts/reassess_log.py` re-runs the assessment on every not-kept file of a log. Change:
`improve-beep-detection-voting`.

### 2026-12-09 — The vote path needs a clock-like pitch (750 Hz or more)

Clock and timer beeps sit above 750 Hz, and a steady tone below it is most likely music (the first sweep over a real log
produced a 494 Hz "clear" in a video whose real timer is 1000 Hz). The vote path to a clear verdict now also requires a
pitch of 750 Hz or more; below it only the strict time grid (the old rule) can make a pitch clear. Timing regularity
stays one vote among five and is never required: recovery times differ, so gaps differ. Change: `improve-beep-detection-voting`.

### 2026-12-09 — A clear timer must respect a human attention limit

A person can react to a group of 3-5 beeps about every 30 s at most; a 30-minute video cannot have hundreds of cues. Measured on
real timers (beeps under 3 s apart as one group): 0.7-1.1 groups per 30 s, groups of 4-7 beeps. A pitch with more than
1.6 groups per 30 s of audio (at least 12 allowed) or a median group over 8 beeps can now be at most weak, whichever path
(grid or vote) would have made it clear. Change: `improve-beep-detection-voting`.

### 2026-12-10 — Attention cap 4 groups per 30 s, pitch floor 550 Hz

Reassessing a real log showed the limits of the two previous entries excluded real Caroline Girvan timers: Tabata/HIIT
videos beep every 10 s (3.3 groups per 30 s, against the cap of 1.6), and her Strong & Lean series beeps at 587 Hz
(against the floor of 750 Hz). The cap is now 4 groups per 30 s and the floor 550 Hz (music-like groups seen: 339-494 Hz). 16 of 22
previously excluded videos become clear. Change: `relax-beep-limits-for-interval-timers`.
