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
