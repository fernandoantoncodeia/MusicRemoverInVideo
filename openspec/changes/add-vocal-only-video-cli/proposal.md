# Proposal

## Why

Training videos often carry background music that is annoying and competes with the instructor's voice. Users want to play their own music while still hearing the instructions. No simple tool does this: stem-separation tooling is audio-only and technical, and re-muxing the result into a video without audio drift is fiddly. DJTool (`../DJTool`) already proves a working approach (Demucs `htdemucs` driven as an external CLI, ffmpeg/ffprobe for decode and encode, splitting of very long sources); this change reuses those ideas in a small standalone tool.

## What Changes

- Add a standalone, cross-platform (Windows and macOS) command-line tool, `vocals-only`, with no GUI and no dependency on DJTool.
- Given a video file, probe its audio streams, separate each into stems, discard every stem except vocals, and write a new video whose audio is vocals only. The video stream is copied untouched (no re-encode).
- The output audio stays sample-accurate in sync with the video: same duration, same start offset, no drift.
- Three input modes: a single file, all video files in a folder, and all video files in a folder plus every subfolder (`--recursive`).
- Originals are never modified or overwritten; output is always named `<name>-vocals<ext>`, beside the source by default or under `--output-dir`; `--output-file` sets the exact path instead.
- Batch runs continue past per-file failures and end with a summary and a non-zero exit code if any file failed.
- Out of scope: GUI, playing or mixing the user's own music, keeping drums/bass/other stems, lyric work, DJTool integration, Linux support (should work but is not a tested target), real-time processing.

## Capabilities

### New Capabilities
- `vocal-only-video-processing`: Turning one video file into a new video with only its vocal audio, in sync, with the video stream preserved, and the CLI behavior around it (arguments, output naming, overwrite policy, dependency checks, exit codes).
- `video-batch-discovery`: Selecting which files to process from a file path, a folder, or a folder tree, and reporting per-file and overall results.

### Modified Capabilities

None. The repository has no existing specs.

## Impact

- New Python package and console entry point in this (currently empty) repository.
- Runtime dependencies: Python 3.10+, Demucs (and PyTorch) for separation, `ffmpeg` and `ffprobe` on PATH or via override variables.
- Disk and CPU: Demucs is heavy; CPU works but is slow, GPU (CUDA on Windows, MPS on Apple Silicon) is used when available. Temporary WAVs need free scratch space of several times the audio size.
- First run downloads the Demucs model weights (network access, one time).
