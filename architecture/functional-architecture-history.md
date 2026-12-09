# Functional architecture history

Append-only. Each entry is a dated decision; the thematic result is in
[functional-architecture.md](functional-architecture.md). Never rewrite or reorder past entries.

### 2026-12-06 — Standalone command-line tool that keeps only the vocals

Remove music from training videos by keeping only the separated vocals, as a standalone CLI for Windows and macOS,
independent of DJTool (whose stem-separation approach inspired the design). Everything that is not a voice is dropped.

### 2026-12-06 — Picture copied, audio replaced, sync is a hard rule

The video stream is copied untouched; only audio is replaced. No drift may be introduced: a result that breaks the
sync rule is a failed file, not a delivered one.

### 2026-12-06 — Three input modes and non-destructive results

One file, a folder, or a folder tree (`--recursive`). Originals are never modified; existing results are skipped
unless `--overwrite`; a batch continues after a failing file and exits non-zero if any failed.

### 2026-12-06 — Result naming: always a `-vocals` suffix

User decision: a result is `<name>-vocals<ext>`, beside the original by default or under `--output-dir` (subfolders
kept). `--output-file` gives an exact path for a single file and is the only case without the suffix. An output equal
to the original is refused.

### 2026-12-06 — Sync defined on start and end positions

The sync rule is checked as "each audio stream starts and ends where it did, within one audio frame", because the
audio encoder's own padding moves the reported duration without moving the sound.

### 2026-12-06 — Self-documenting command line

`--help` must describe every option with examples, exit statuses and environment variables. User-facing documents:
README, INSTALL (including GPU setup), USAGE and TESTING.

### 2026-12-06 — GPU use is automatic and explained

`--device auto` prefers CUDA, then Apple MPS, then CPU, and the tool states the device in use and explains a missing GPU
when an NVIDIA card is present.

### 2026-12-06 — Real validation on the sample video on every change

The sample `sample/10_Min_Bis and Tris.mp4` is the key test asset. Every regression run transforms it with the real
engine and compares original against transformed. Because the sample holds almost no music, a second scenario mixes in
music of known content and compares against the clean original.

### 2026-12-07 — Opt-in `--keep-beeps` restores timer beeps

Demucs removes timer beeps because they are not voices, which erases the set start/end cues in workout videos (some
contain only music and beeps). Restoring them is opt-in (`--keep-beeps`), restores only near-pure tones that recur at
one pitch and that the separation removed, and brings back only the narrow band around the pitch, during the beep,
so the music stays out. Other cue sounds and a manual pitch option are out of scope. Change: `add-keep-beeps`.

### 2026-12-07 — Beeps are judged per video: automatic when clear, a warning when unsure

Revises the entry above: instead of off-by-default, each video's original audio is assessed before separation. A clear
timer pattern (at least 5 loud, long beeps at one pitch, mostly on a regular time grid) turns beep keeping on by
itself; weak signs leave it off and add a warning at the end of the run naming the file; `--keep-beeps` forces it on
and `--no-keep-beeps` forces it off (both together are a usage error). A clear-pattern video therefore now differs from
what earlier versions produced. Change: `add-keep-beeps`.

### 2026-12-07 — `--only-beeps`: a video whose only sound is its timer beeps

For users who want just the set start/end cues to play over their own music. The result keeps the picture and holds only
the beeps (silence elsewhere), named `<name>-beeps<ext>`. It restores every beep-like pitch (the explicit request
replaces the clear/weak judgement), needs no separation engine, and a video with no beeps is skipped instead of
producing a silent video. It cannot be combined with `--keep-beeps` / `--no-keep-beeps`. Change: `add-only-beeps-mode`.

### 2026-12-07 — `--only-beeps` keeps the clear timer's pitch alone when there is one

Revises the entry above: keeping every beep-like pitch always let stray tones from voice and music into the result
(517 and 603 Hz beside an injected 991 Hz timer in the full sample), so it was not silent outside the beeps. With a
clear timer only its pitch is kept; with none, every beep-like pitch is, so weak signs are still honoured. Change:
`add-only-beeps-mode`.

### 2026-12-07 — One file, name or folder never stops a batch

A 2005-file run died at an emoji file name (console encoding error while printing). File names are now printed with
unencodable characters as escapes, reporting never fails a file, and unreadable folders are skipped during discovery.
Change: `fix-batch-survives-unprintable-names`.

### 2026-12-09 — Timer beeps are recognised by agreement of several mechanisms

A real batch of 2005 videos left 640 files at "possible timer beeps, not kept", among them every MetaShred video and
nearly every Caroline Girvan video, whose timers do beep after each exercise. The clear verdict demanded a strict time
grid, which timers dropped by hand never have. The verdict is now a vote of independent signs (loud and long, one
precise pitch, steady level, spread over the video, rhythm), so a steady timer tone is kept without a regular grid
while drifting voice or music at the same pitch is not. A past log can be re-assessed to find the videos to redo.
Change: `improve-beep-detection-voting`.
