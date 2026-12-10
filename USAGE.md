# Using vocals-only

```
vocals-only [options] PATH
```

`PATH` is a video file or a folder. `vocals-only --help` prints the same information as this page, in short.

## Choosing what to process

| You give | What is processed |
| --- | --- |
| a video file | that file |
| a folder | the videos directly inside it |
| a folder and `-r` / `--recursive` | the videos inside it and inside **all** its subfolders |

Videos are recognised by extension, in any letter case: `mp4 mkv mov avi webm m4v wmv flv ts`. Other files are ignored.
Files whose name ends in `-vocals` (this tool's own results, also while being written) are never used as input, so
running the same command twice is safe.

## Where the results go

| Option | Result path |
| --- | --- |
| *(none)* | beside the original: `D:\Training\a\lesson.mp4` → `D:\Training\a\lesson-vocals.mp4` |
| `-o DIR`, `--output-dir DIR` | under `DIR`, named `<name>-vocals<ext>`. With a folder as `PATH` the subfolders are reproduced: `D:\Training\a\lesson.mp4` → `DIR\a\lesson-vocals.mp4` |
| `--output-file FILE` | exactly `FILE` — no `-vocals` added, and its extension picks the container. Only for a **single input file**; with a folder it is refused before any work |

`--output-file` wins over `--output-dir` if both are given. Output folders are created when needed. The container of
the result is the container of the output name, so by default it equals the original's.

An output that already exists is **skipped** (so an interrupted batch can simply be run again); `--overwrite` replaces
it. A result that would be the original file itself is refused.

## Options

| Option | Meaning |
| --- | --- |
| `-r`, `--recursive` | include all subfolders when `PATH` is a folder |
| `-o`, `--output-dir DIR` | put results under `DIR` |
| `--output-file FILE` | exact output path, single file only |
| `--overwrite` | replace existing result files |
| `--dry-run` | list inputs and planned outputs, write nothing, need no dependencies |
| `--model NAME` | Demucs model, default `htdemucs`. Others (for example `htdemucs_ft`: slower, a little cleaner) are downloaded on first use |
| `--device auto\|cpu\|cuda\|mps` | where to compute; `auto` (default) = NVIDIA GPU, else Apple GPU, else CPU |
| `--segment-minutes N` | separate audio longer than `N` minutes (default 30) in equal pieces; lower it if memory runs out |
| `--keep-beeps` | always put timer beeps back, even when the check is not sure (see [Timer beeps](#timer-beeps)) |
| `--no-keep-beeps` | never keep beeps and skip the check |
| `--only-beeps` | write videos whose only sound is the timer beeps (`<name>-beeps<ext>`); needs no Demucs or GPU (see [Timer beeps](#timer-beeps)) |
| `--demucs-cmd CMD` | how to start Demucs when not found automatically |
| `-V`, `--version` | print the version |
| `-h`, `--help` | print the help |

Environment: `VOCALS_ONLY_FFMPEG` and `VOCALS_ONLY_FFPROBE` (full paths); `TEMP` / `TMPDIR` (where temporary files go).

## Recipes

Clean one video, keep it beside the original:
```
vocals-only "D:\Courses\Module 1\Intro.mp4"
```

Clean a whole course, leave the originals alone and collect the results in one place:
```
vocals-only D:\Courses -r -o D:\Courses-clean
```

See what a command would do first:
```
vocals-only D:\Courses -r -o D:\Courses-clean --dry-run
```

Redo files after changing the model:
```
vocals-only D:\Courses -r --model htdemucs_ft --overwrite
```

Choose the exact file name:
```
vocals-only Intro.mp4 --output-file "D:\To watch\Intro (voice only).mp4"
```

## What you will see

```
Demucs 4.1.0, model htdemucs, device cuda
[1/3] Intro.mp4
    extracting audio stream 1/1
    separating a0
    writing output video
    done -> D:\Courses\Intro-vocals.mp4
[2/3] Part 2.mp4
    skipped: D:\Courses\Part 2-vocals.mp4 already exists (use --overwrite to replace it)
[3/3] broken.mp4
    FAILED: ffprobe on broken.mp4 failed (exit 1): ... Invalid data found when processing input

Processed 1, skipped 1, failed 1 of 3 file(s).
  FAILED D:\Courses\broken.mp4: ffprobe on broken.mp4 failed ...
```

Files are skipped (not failed) when their result exists, or when they have **no audio stream**.

### Timer beeps

Workout and interval videos mark the start and end of each set with a short, pure tone. Demucs removes it, because it
is not a voice. So before separating, the tool listens to the original for such tones: loud, almost a single pitch, a
fraction of a second long, repeating at one pitch.

| What it finds | What happens |
| --- | --- |
| a **clear timer**: loud, long beeps that are one steady tone (same pitch to within a few Hz, same level), turn up through the whole video and either follow a schedule (every 20 s, say) or are numerous (12+, as when a beep follows each exercise) at 550 Hz or higher (lower steady tones are taken for music), and no more than about 4 beep groups per 30 s (a Tabata beeps every 10 s; a tone far more often is not a cue) | they are kept automatically; the output says `timer beeps detected (34 at 1000 Hz); keeping them` |
| **weak signs**: loud, long tones of one pitch that repeat but drift in pitch or level, or are too few to be sure | nothing is kept; the file is named in a warning after the summary, with how to keep them |
| nothing | nothing happens |

To check which videos of an earlier run would now keep their beeps (without running Demucs), use
`python scripts/reassess_log.py run.log`: it writes a report and a list of sources to redo with `--overwrite`.

Only a narrow band around the beep's pitch is brought back from the original, only while it sounds, with faded ends, so
the music around it stays out. A beep that is not a pure tone loses some brightness but keeps its pitch and rhythm.
Voices are never duplicated, and length and sync are unchanged.

- `--keep-beeps` skips the judgement and restores every beep-like tone it finds (use it for a file that was only
  warned about, together with `--overwrite`). It needs numpy and stops with exit status 2 without it.
- `--no-keep-beeps` turns the whole check off. Giving both is an error.
- Without numpy and without either option the check is skipped, with one note.
- `--only-beeps` writes `<name>-beeps<ext>`: the original picture and, as sound, only the beeps (silence elsewhere: no
  voice, no music). It keeps every beep-like tone it finds, so check the reported count and pitch. It does not use
  Demucs, the GPU or `--model`/`--device`/`--segment-minutes`/`--demucs-cmd`, and a 12-minute video takes seconds. A
  video without beeps is skipped with a message and no file is written. It cannot be combined with `--keep-beeps` or
  `--no-keep-beeps`.
- The warning never changes the exit status.

```
Processed 3, skipped 0, failed 0 of 3 file(s).

Warning: possible timer beeps were found but not kept (the evidence was not clear):
  D:\Workouts\Hammer.mkv: 11 tones at about 452 Hz
  Re-run those files with --keep-beeps (and --overwrite) to keep them.
```

### Exit status

| Code | Meaning |
| --- | --- |
| 0 | every selected file was processed or deliberately skipped |
| 1 | at least one file failed; the others were still processed |
| 2 | bad command line, path not found, or missing dependency; nothing was processed |
| 130 | interrupted with Ctrl-C; temporary files removed, originals untouched |

## How the sync is kept

Each audio stream is decoded losslessly, separated, converted back to its own sample rate and trimmed or padded to
exactly its original number of samples, and written back with its original start offset on the video's timeline.
Audio longer than `--segment-minutes` is cut into equal pieces at exact sample boundaries (each separated with a 2 s
margin that is trimmed away), then joined with no gap or overlap, so nothing can accumulate. Finally the written file
is probed again, and the file fails if any audio stream starts or ends more than one audio frame (about 25 ms) away from
the original's. The video stream is copied, never re-encoded.

## Performance and resources

- **Speed.** An NVIDIA RTX 5080 does 11 minutes of audio in about 30 s in total (roughly 20x real time). A fast
  24-thread desktop CPU is about real time; laptops can be several times slower than real time.
- **Memory.** Demucs works on 8-second chunks, so GPU memory is modest; system memory grows with the length of one
  piece (`--segment-minutes`).
- **Disk.** Temporary files take about 5x the audio as 16-bit stereo WAV, roughly 0.9 GB per hour of audio, in the
  system temp folder. The tool checks free space first and removes the files afterwards, also on Ctrl-C.
- **Output size.** The picture is copied, so the result is about the size of the original minus the old audio plus
  the new audio.

## Limits and good to know

- Only voices are kept. Sound effects, demonstrations and keyboard clicks are removed with the music, and loud or
  voice-like music may leave a faint trace.
- The vocals are re-encoded: AAC 192 kb/s for mp4/mov/m4v/mkv/ts/flv, Opus for webm, MP3 for avi, WMA for wmv.
  Surround audio comes out as stereo.
- Subtitles, chapters and metadata are kept. If a container cannot hold a subtitle format, the subtitles are left out
  with a warning.
- A video whose audio is multi-language keeps every language as its own stream, each separated on its own.
- Beep detection looks for pure tones. Cues made of several tones, bells and whistles are not recognised. The verdict
  is a vote of several signs (see above), so a timer with irregular intervals is still kept when its tone is steady.
- Files you name explicitly must have one of the video extensions above.

## Troubleshooting

See the table at the end of [INSTALL.md](INSTALL.md). For a file that fails, the message after `FAILED` carries the
last lines of the underlying ffmpeg or Demucs error.
