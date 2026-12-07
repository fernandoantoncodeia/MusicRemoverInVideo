# Design

## Context

The repo is greenfield (only a LICENSE). DJTool (`../DJTool/core/src/djtool_core/track_preprocessing`) is the reference: it drives Demucs as an external CLI subprocess (`demucs -n <model> -d <device> -o <dir> <wav>`, UTF-8 env forced, cancellable, output at `<out>/<model>/<input-stem>/<stem>.wav`), shells out to `ffprobe`/`ffmpeg` resolved from env override or PATH, normalizes input to WAV first, trims trailing dots/spaces from the input stem because Windows cannot create such folders, and cuts sources over one hour into equal parts to bound memory. We keep those ideas, not the code (DJTool is LGPL and its coupling to its catalogue/manifest is not wanted). See proposal.md for scope.

## Goals / Non-Goals

**Goals:**
- One command, minimal flags, same behavior on Windows and macOS.
- Sample-accurate sync by construction, not by after-the-fact correction.
- Bounded memory for multi-hour videos.

**Non-Goals:**
- Reimplementing separation; no custom models or training.
- Keeping non-vocal stems or offering a stem picker.
- Packaging as a native installer (pip/pipx install is enough).

## Decisions

1. **Python package with console script `vocals-only`** (argparse, stdlib only for the CLI layer). Alternative: a Node/Go binary shelling to Demucs; rejected because Demucs is Python anyway and one runtime is simpler to install on both OSes.

2. **Separation via Demucs CLI subprocess, model `htdemucs`, `--two-stems=vocals`.** Same adapter pattern as DJTool; isolates PyTorch from our process and lets tests substitute a fake executable. Only `vocals.wav` is read; `no_vocals.wav` is deleted immediately. Alternative: import `demucs.api` in-process; rejected for memory lifetime and Windows encoding issues DJTool already hit. Model selectable with `--model` (default `htdemucs`).

3. **Sync strategy.** For each audio stream: `ffprobe` gives `start_time`, `duration`, `sample_rate`, `channels`. Extract to a 44.1 kHz stereo float/PCM WAV (`-map 0:a:N`, no resampling surprises since Demucs resamples to 44.1k itself), separate, then convert the vocals WAV back to the original sample rate and channel count, and pad/trim with `apad`/`atrim` to exactly the original sample count. Mux with `-c:v copy`, `-map` for all non-audio streams from the original (subtitles, chapters, attachments, metadata), and apply the original audio `start_time` relative to the container start with `-itsoffset` on the audio input (ffmpeg shifts the source so its container start becomes 0). Since the WAV is a lossless full-length decode, there is no timestamp-dependent step that can accumulate drift. Alternative: mix stems in the audio domain; unnecessary because we only want vocals.

4. **Audio re-encode codec.** Re-encode vocals with a codec valid for the container: AAC (mp4/mov/m4v, 192 kbps), the same codec family as the source where cheap to match (AAC for mkv, Opus for webm), with codec-per-container table and AAC fallback. Alternative: always output mkv; rejected because users expect the same container.

5. **Long inputs.** Audio longer than a segment limit (default 30 min) is cut into equal WAV segments by sample count (`-ss/-t` on the decoded WAV, not on timestamps), each separated sequentially, then concatenated losslessly via the ffmpeg concat demuxer on WAVs. A short crossfade is not used: segments are cut at exact sample boundaries and Demucs' own edge artifacts are mitigated with a small overlap (default 2 s) trimmed after separation. Equal-length splitting mirrors DJTool's `plan_segments`.

6. **File discovery.** `pathlib` walk (`iterdir` / `rglob`), extension allow-list, case-insensitive, skip files matching `*-vocals.*` and, with `--output-dir`, skip that directory when it lies inside the input tree. Output path derived by a pure function so `--dry-run` and the real run agree.

7. **Atomic output.** Mux to `<final>.partial<ext>` in the output folder, `os.replace` on success; scratch lives in a per-file `tempfile.mkdtemp` removed in `finally` (also on Ctrl-C). Sanitize the Demucs input name (`input.wav` fixed name) so odd source names never reach Demucs paths.

8. **Dependencies.** `ffmpeg`/`ffprobe` via `VOCALS_ONLY_FFMPEG`/`VOCALS_ONLY_FFPROBE` env override else PATH; Demucs executable via `--demucs-cmd` or PATH or `python -m demucs`. `--device auto` picks cuda, then mps, then cpu by asking torch in a one-line subprocess; failure falls back to cpu. A `doctor` check runs at startup and prints install hints (winget/choco, brew).

9. **Verification of sync** is part of the pipeline: after muxing, ffprobe the output and fail the file if any audio stream's start or end position differs from the original's by more than one audio frame, positions taken relative to each container's start and the end compared with the decoded length of the original audio (encoder priming and padding move reported durations by up to a frame, so positions are compared, not durations).

10. **Real validation on the sample video.** `scripts/validate_sample.py`, run by the test suite on every change, transforms `sample/10_Min_Bis and Tris.mp4` with the real Demucs and compares original and transformed (structure, integrity, sync at several points, voice kept). The sample holds almost no music, so a second scenario mixes in deterministic synthetic music and compares against the clean original. Alternative: a fake engine only; rejected because it cannot show that separation or sync works on real material.

11. **GPU.** `--device auto` asks Demucs's own PyTorch for cuda, then mps. The reference GPU (RTX 5080, Blackwell) needs PyTorch built for CUDA 12.8, installed together with torchaudio from the same index; the tool explains an unusable NVIDIA GPU instead of silently running on the CPU.

## Risks / Trade-offs

- [Demucs is slow on CPU (roughly real-time or slower)] → report progress/ETA, auto-select GPU, document expected times.
- [Vocal stem can contain artifacts or leave faint music bleed] → accepted; the goal is intelligibility. Expose `--model` to try others.
- [Non-speech content (sound effects, demos) is removed along with music] → documented; vocals-only is the requested behavior.
- [Temporary disk use of several GB per hour of audio] → process one file at a time, delete scratch per file, check free space up front.
- [Segment boundaries could produce audible seams] → overlap-and-trim at boundaries; covered by a test with a synthetic tone.
- [Exotic containers (wmv, flv) may reject chosen audio codec] → per-container codec table with AAC/MP3 fallback, failure reported per file.

