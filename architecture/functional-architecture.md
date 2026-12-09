# Functional architecture

What vocals-only does for its users, as it is now. Decisions and their dates are in
[functional-architecture-history.md](functional-architecture-history.md); the physical design is in
[technical-architecture.md](technical-architecture.md).

```mermaid
flowchart LR
    User([User]) -->|path + options| Select[Select videos]
    Select -->|file, folder, or folder tree| Plan[Plan results]
    Plan -->|source and result path pairs| Process[Remove music from one video]
    Process --> Assess[Assess beep pattern]
    Assess -.->|"clear, or --keep-beeps"| Beeps[Restore timer beeps]
    Beeps -.-> Process
    Assess -.->|weak signs| Report
    Assess -.->|"--only-beeps"| BeepsOnly[Write beeps-only video]
    BeepsOnly -.-> Results
    Process -->|vocals-only video| Results[(Result videos)]
    Process -->|per-file status| Report[Progress and summary]
    Report --> User
    Originals[(Original videos)] --> Select
    Originals --> Process
```

## Purpose and users

The user has videos, typically training videos, whose background music is annoying. They want the same videos with
only the voices left, so they can play their own music and still hear the instructions. The tool is a standalone
command-line program for Windows and macOS; it has no interface other than its command line and its output files.

## Capabilities

### Selecting videos

- The input is one path: a video file, a folder, or a folder with `--recursive`.
- A folder yields the videos directly inside it; recursion adds every nested subfolder.
- Videos are recognised by extension (mp4, mkv, mov, avi, webm, m4v, wmv, flv, ts), case-insensitively.
- The tool's own results (names ending in `-vocals` or `-beeps`, also while being written) are never selected, so a command can be
  repeated safely.
- A path that does not exist, or a single file that is not a video, is refused before any work.

### Planning results

- Every result is named `<name>-vocals<ext>` (`<name>-beeps<ext>` with `--only-beeps`), in the original's container.
- By default it sits beside its original. `--output-dir` puts it under another folder, reproducing the subfolder
  layout of the input folder. `--output-file` names the exact result for a single input file and is the only case
  where no `-vocals` is added; it is refused together with a folder.
- A result that would be the original file itself is refused.
- `--dry-run` shows the plan and does nothing else; it needs no installed dependency.

### Removing the music from one video

- Every audio stream of the video is replaced by its vocals; the picture, other streams, chapters and metadata are
  kept, and the picture is never re-encoded.
- The vocals keep the stream's sample rate, channel layout (up to stereo), language and title tags, default flag, and
  position on the video's timeline.
- **Sync rule:** each audio stream starts and ends where the original did, to within one audio frame, at every point of
  the file. A written video that breaks this rule is not delivered: the file fails.
- A video with no audio stream is skipped with a message. A result that already exists is skipped unless `--overwrite`.
- Everything that is not a voice is removed: sound effects and demonstrations disappear with the music, and a trace of
  music can remain.
- A result appears only when complete. An interruption or failure leaves no partial result and no temporary data, and
  never touches the original.

### Keeping timer beeps

- Each video's audio is assessed before separation. A **clear** timer pattern turns beep keeping on automatically, and
  the run says so and how to turn it off. A pitch is judged by a vote of independent signs: its tones are loud and long,
  sit at one precise pitch (a timer tone does not drift, voices do), keep one level, turn up through the whole video and
  follow some rhythm. A strict time grid is not required: timers dropped by hand after each exercise are kept. **Weak
  signs** (a few similar tones, or tones that drift or vary) leave keeping off and are listed in a warning at the end of
  the run, naming the file and the option that would keep them. Anything less is silent.
- A past run's log can be re-assessed (`scripts/reassess_log.py`) to list the videos that would now keep their beeps.
- `--keep-beeps` forces keeping on whatever the assessment says; `--no-keep-beeps` forces it off and skips the analysis.
  Giving both is a usage error. The warning never changes the exit status.
- When on, the beeps of the stream (near-pure tones, 0.1-3 s, recurring at one pitch, removed by the separation) are
  restored into its vocals, only the narrow band around the pitch and only while it sounds, with faded edges, so the
  music around it stays out. Voices are never duplicated.
- The run states how many beeps were kept and at which pitch. Length and sync are unchanged.

### Beeps only (`--only-beeps`)

- The result keeps the picture and every audio stream holds only the timer beeps of its original, silence elsewhere
  (no voice, no music), at their original positions; length and sync are unchanged. It is named `<name>-beeps<ext>`.
- When the video has a clear timer only its pitch is kept (stray tones from voice or music stay out); when it has none,
  every beep-like pitch found is kept, and the run states the count and pitch. A video with no beeps is skipped with a message and no result.
- No separation engine is used, so Demucs and the GPU are not needed; ffmpeg and numpy are. The option cannot be
  combined with `--keep-beeps` or `--no-keep-beeps`.

### Reporting

- Progress is shown per file and stage. The run ends with a summary of processed, skipped and failed files and the
  reason for each failure.
- No single file, file name or folder stops a batch: names the console cannot show print as `🔥`-style escapes, and an
  unreadable folder is skipped.
- Exit status: 0 all processed or skipped; 1 some file failed (the rest were still processed); 2 invalid command line,
  missing path, or missing dependency (nothing processed); 130 interrupted.
- Missing dependencies are named, with how to install them, before any file is touched. When an NVIDIA GPU exists but
  cannot be used, the tool says so and why it is slower.
- `--help` documents every option, with examples, exit statuses and environment variables.

### Choosing the compute device

- `auto` uses an NVIDIA GPU if available, else an Apple GPU, else the CPU; the user can force `cpu`, `cuda` or `mps`.
  The device in use is announced at the start of a run.

## Verification as a product capability

The behaviour above is checked against a real video: the project's sample is transformed with the real separation
engine and compared with the original (structure, integrity, sync at several points, voice kept) and, with music of
known content mixed in, against the clean original (voice recovered, music removed). This runs with every regression
test run. See [TESTING.md](../TESTING.md).
