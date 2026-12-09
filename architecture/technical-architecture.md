# Technical architecture

How vocals-only is built, as it is now. Decisions and their dates are in
[technical-architecture-history.md](technical-architecture-history.md); behaviour is described in
[functional-architecture.md](functional-architecture.md).

```mermaid
flowchart TB
    subgraph Python["vocals-only (Python 3.10+, standard library only)"]
        CLI[cli.py: arguments, batch loop, exit codes]
        Disc[discovery.py: file selection, output paths]
        Pipe[pipeline.py: per-file pipeline]
        Seg[segments.py: segment plan, WAV cut and join]
        Beeps[beeps.py: beep detection and band-limited restore, numpy]
        Probe[probe.py: ffprobe JSON parsing]
        Codec[codecs.py: encoder per container]
        Tools[tools.py: tool lookup, device detection, subprocess runner]
        CLI --> Disc
        CLI --> Tools
        CLI --> Pipe
        Pipe --> Probe
        Pipe --> Seg
        Pipe -.->|"assess, restore"| Beeps
        Pipe --> Codec
        Pipe --> Tools
    end
    Tools -->|subprocess| FFmpeg[[ffmpeg / ffprobe]]
    Tools -->|subprocess| Demucs[[Demucs + PyTorch]]
    Demucs -->|CUDA / MPS / CPU| HW[(GPU or CPU)]
    FFmpeg --> Files[(Videos on disk)]
    Pipe --> Temp[(Temp folder: WAV working files)]
    Validate[scripts/validate_sample.py] -->|runs| CLI
    Validate -->|compares| Files
```

## Runtime

- Python package `vocals_only` (`src/` layout), console script `vocals-only`. The package itself depends only on the
  standard library. ffmpeg, ffprobe and Demucs are external programs run as subprocesses with a UTF-8 environment, so
  PyTorch never loads into the tool's process and Windows code-page problems with non-ASCII paths do not arise.
- The tool's own console output is also code-page safe: stdout/stderr are reconfigured to `backslashreplace`, so a file
  name with characters the console lacks (emoji) prints as `\U0001f525` escapes instead of raising. Reporting a
  file never fails it; any unexpected exception in one file is recorded as that file's failure and the batch goes on.
  Folder listing uses `os.walk`, which skips unreadable folders instead of aborting.
- Dependency lookup: ffmpeg/ffprobe via `VOCALS_ONLY_FFMPEG`/`VOCALS_ONLY_FFPROBE` or `PATH`; Demucs via
  `--demucs-cmd`, `demucs` on `PATH`, or `python -m demucs`. A `--help` self-check runs Demucs before any file is
  touched. Install extra `separation` = `demucs` + `numpy` (Demucs does not declare numpy).
- Device detection (`auto`) asks the PyTorch that Demucs uses (the interpreter beside the Demucs launcher, or the
  current one for `-m demucs`) for cuda, then mps, else cpu; any failure means cpu. Demucs is started with the chosen
  `-d` value.

## Per-file pipeline

1. **Probe** with ffprobe: audio streams (position, rate, channels, start time, duration, language/title tags,
   default flag), presence of video and subtitles. No audio: skip.
2. **Scratch check**: free space in the temp folder against about 5x the audio as 44.1 kHz stereo 16-bit PCM.
3. **Per audio stream**: extract losslessly to WAV (44.1 kHz, stereo, 16-bit; the format Demucs works in) → plan
   segments → separate each (`demucs -n <model> -d <device> --two-stems=vocals`; only `vocals.wav` is kept) →
   normalise to the same PCM format → trim each segment to its core and join by exact sample counts →
   convert back to the stream's own rate and up-to-stereo channel count, padded or trimmed to exactly the original
   number of samples.
   Beep handling (unless `--no-keep-beeps`): right after extraction `beeps.py` assesses the original WAV (candidates with sub-bin pitch,
   pitch clusters, beep-like gate, five-voter ballot) as clear, weak or none; clear, or `--keep-beeps`, turns restoration on, weak
   returns a warning that `cli.py` prints after the summary. Restoration runs between the join and the conversion back: `beeps.py` reads the original and the joined vocals
   (same length, same alignment), finds beep candidates (STFT, 2048/512, energy of the strongest bin and its
   neighbours at least 60 % of the frame, RMS at least 0.02, 100 ms to 3 s, gaps up to 60 ms merged), keeps pitches
   of a beep-like pitch (3+ tones within 3 %, at least 70 % of them 150 ms or longer with RMS 0.07 or more; a clear verdict
   also needs a strict 5-120 s grid of 5+ tones covering 40 % of the pitch, or 4 of 5 votes (pure, tonal within 3 Hz,
   steady level, spread over 3 of 10 slices, rhythm) with 12+ tones at 750 Hz or more; either way the pitch must pass the attention limit: groups of beeps under 3 s apart, at most 1.6 groups per 30 s) whose band energy in the vocals is at least 10 dB below the original's,
   and adds the original band-passed to pitch +/- 60 Hz with 10 ms fades. Analysis reads about 60 s at a time; numpy
   is imported only here; `cli.py` checks it up front for `--keep-beeps` (exit 2) and in auto mode skips the assessment with one warning.
   With `--only-beeps` the separation is replaced by a silent WAV of the original's exact length into which every
   beep-like pitch of the assessment (or only the clear one) is restored (vocals test off); Demucs and the device are not resolved, and a file
   whose streams have no beep is skipped before anything is written. With a clear verdict only the clear pitch is
   restored, otherwise every beep-like pitch.
4. **Mux** with ffmpeg: video, subtitles and attachments copied, vocals encoded with the container's audio encoder
   (`codecs.py`), original start offset applied with `-itsoffset`, tags and default flag restored, metadata and
   chapters from the original. Written to `<name>-vocals.partial<ext>`; if subtitles cannot be kept in the container the
   mux is retried without them, with a warning.
5. **Verify**: each audio stream's start (ffprobe) and end (start + the length obtained by decoding the written stream,
   since MKV only declares a rounded one) must be within one audio frame (1152 samples plus 2 ms) of the original's. Then an atomic rename to the final name.
6. **Cleanup** in `finally`: partial file and temp folder are removed on success, failure and Ctrl-C.

## Sync mechanics

The extracted WAV is a lossless, full-length decode, so no timestamp-dependent step can accumulate drift. Segments
are cut by sample count: cores tile the stream exactly (equal lengths, N = ceil(length / limit)), each fed with a 2 s
margin on each side that is cut away after separation. The decoded stream includes the source encoder's priming
samples and the container reports a matching start time; the tool restores the stream's start relative to the container start with `-itsoffset` (ffmpeg shifts the source so its container start is 0), checks the end against the decoded length of the original audio, and the
AAC encoder's own priming moves reported start and length by up to one frame without moving the sound. For that reason
the check compares start and end positions rather than raw durations. MP3 in AVI has no header that tells a decoder
to skip the encoder's 1105 delay samples, so for `.avi` outputs that many samples are cut from the start of each
final WAV (and not padded back): the sound then plays at its original time and ends within one MP3 frame of it.

## Output naming and discovery

Pure functions in `discovery.py` (`derive_output`, `plan_jobs`) are shared by the dry run and the real run, so both
always agree. Own outputs are recognised by a `-vocals` or `-beeps` (or `.partial`) stem suffix.

## Testing

- `tests/`: unit and end-to-end tests with ffmpeg-generated videos and `tests/fixtures/fake_demucs.py`.
- `scripts/validate_sample.py` (run by `tests/test_sample_validation.py`): real Demucs on `sample/10_Min_Bis and
  Tris.mp4`, scenarios `as-is` and `with-music` (deterministic synthetic music mixed in), comparing original and
  transformed with numpy on 16 kHz mono envelopes and waveforms. Fails rather than skips when Demucs is missing.
- `scripts/check_architecture_docs.py` (run by `tests/test_architecture_docs.py`): the architecture documents and
  the per-change gate records.

## Environment facts

- Reference machine: Windows 11, NVIDIA GeForce RTX 5080 (Blackwell, compute capability 12.0), which needs a
  PyTorch build for CUDA 12.8 (`cu128`); torch and torchaudio must come from the same index.
- Measured on it: 11 minutes of audio in about 30 s end to end on the GPU (Demucs about 21 s of that, the final mux
  about 9 s).
