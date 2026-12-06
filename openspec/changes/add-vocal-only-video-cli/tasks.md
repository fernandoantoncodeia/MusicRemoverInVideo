# Tasks

## 1. Project scaffold
- [x] 1.1 Create Python package `vocals_only` with `pyproject.toml`, console script `vocals-only`, Python >=3.10, pytest dev extra
- [x] 1.2 Add README with install steps for Windows (winget ffmpeg, pipx/pip, demucs) and macOS (brew ffmpeg), plus usage examples

## 2. Tool resolution and environment
- [x] 2.1 Resolve ffmpeg/ffprobe via env override or PATH; clear error naming the missing tool and install hint
- [x] 2.2 Resolve the Demucs command (`--demucs-cmd`, PATH, `python -m demucs`); check version
- [x] 2.3 Implement device auto-detection (cuda, mps, cpu) with `--device` override and cpu fallback
- [x] 2.4 Force UTF-8 environment for subprocesses; verify paths with spaces and non-ASCII on Windows

## 3. Discovery and CLI
- [x] 3.1 Implement argparse CLI: `path`, `--recursive`, `--output-dir`, `--output-file` (single file only, error with folders), `--overwrite`, `--dry-run`, `--model`, `--device`, `--segment-minutes`
- [x] 3.2 Implement video discovery (file, folder, recursive) with extension allow-list and exclusion of `*-vocals.*` outputs and the output dir
- [x] 3.3 Implement pure output-path derivation (`--output-file` wins; else `<name>-vocals<ext>` under `--output-dir` with relative subfolders, or beside the source; refuse when output resolves to the input) shared by dry-run and real run
- [x] 3.4 Implement batch loop with per-file error capture, summary, and exit codes

## 4. Per-file pipeline
- [x] 4.1 ffprobe wrapper returning audio streams (index, codec, rate, channels, start_time, duration, tags) and video presence
- [x] 4.2 Extract each audio stream to a lossless WAV in a per-file temp dir (cleaned in `finally`, including on Ctrl-C)
- [x] 4.3 Demucs adapter: run `--two-stems=vocals`, collect `vocals.wav`, delete `no_vocals.wav`, surface stderr on failure
- [x] 4.4 Segmenting for long audio with overlap-and-trim and lossless rejoin by exact sample counts
- [x] 4.5 Convert vocals back to original sample rate/channels and pad/trim to the exact original sample count
- [x] 4.6 Mux: copy video and other streams, replace audio streams in order keeping tags, apply original start offsets, container-appropriate codec table
- [x] 4.7 Atomic write via `.partial` file and `os.replace`; skip-if-exists unless `--overwrite`
- [x] 4.8 Post-mux sync check comparing output and original audio durations (tolerance one audio frame)

## 5. Tests
- [x] 5.1 Unit tests: discovery, output-path derivation, ffprobe parsing, codec table, segment planning
- [x] 5.2 Fake Demucs executable fixture (copies input to `vocals.wav`) for fast end-to-end tests
- [x] 5.3 End-to-end test with ffmpeg-generated video (tone with start offset): verify video stream copied, duration and offset preserved, no drift
- [x] 5.4 Tests for no-audio file, multiple audio streams, existing output, interrupted run, one bad file in a batch
- [ ] 5.5 Manual smoke test with real Demucs on a short sample on both Windows and macOS; record timings

## 6. Documentation
- [x] 6.1 Document expected performance (CPU vs GPU), disk needs, first-run model download, and the vocals-only caveat for sound effects

## 7. Real validation, GPU, documentation, architecture
- [x] 7.1 Real validation script `scripts/validate_sample.py` comparing original and transformed on the sample video (as-is and with-music scenarios) and `tests/test_sample_validation.py` running it with the normal suite
- [x] 7.2 Run the tool on the sample with a real Demucs and calibrate the validation thresholds from measured results
- [x] 7.3 Make the tool run on the NVIDIA GPU of this computer (CUDA 12.8 PyTorch), announce the device, explain an unusable GPU
- [x] 7.4 Document the command line in `--help`: every option, examples, exit statuses, environment variables
- [x] 7.5 Write README, INSTALL (including GPU), USAGE and TESTING documents
- [x] 7.6 Create the architecture documents (functional and technical references and histories), the gate record for this change, and a checker run by the test suite
