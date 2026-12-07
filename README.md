# vocals-only

**Take the music out of a video and keep the voices — perfectly in sync with the picture.**

Many training videos come with background music that is annoying and competes with the instructor. `vocals-only`
rewrites such a video so that only the vocals remain in the sound track. You can then play your own music and still
hear every instruction.

```
vocals-only "Safety Training.mp4"        ->  Safety Training-vocals.mp4
```

## What it does

For every video it is given the tool:

1. reads the video's audio stream(s);
2. uses the [Demucs](https://github.com/facebookresearch/demucs) neural network to split each one into *vocals* and
   *everything else* (music, effects, noise);
3. discards everything except the vocals, but keeps **timer beeps** (the cues that mark the start and end of a set in
   workout videos): it checks each video for them and puts them back, without the music around them (see
   [USAGE.md](USAGE.md#timer-beeps)); with `--only-beeps` it keeps *only* the beeps, with no separation engine
   needed;
4. writes a **new** video with the **original picture, copied bit for bit** (no re-encoding, no quality loss) and the
   vocals as sound.

Guarantees:

- **No drift.** The new audio starts and ends exactly where the original did, at every point of the file, however long
  the video is. The tool verifies this on every file it writes and fails the file otherwise.
- **Originals are never touched.** Results go to a new file (`<name>-vocals.<ext>` by default). Results are written
  to a temporary name and renamed only when complete, so an interruption never leaves a half-written video.
- **Works on one file, a folder, or a whole tree**, on Windows and macOS, from a plain command line.
- **A batch survives bad files.** One corrupt video does not stop the rest; failures are listed at the end.
- Everything else in the file is kept: the picture, subtitles, chapters, metadata, and every audio stream with its
  language and title tags (each audio stream is processed).

## Quick start

```
# from a checkout of this repository, plus ffmpeg: see INSTALL.md for every step
pip install ".[separation]"

vocals-only lesson.mp4                     # one file
vocals-only D:\Training                    # every video in a folder
vocals-only D:\Training -r                 # ... and in all its subfolders
vocals-only D:\Training -r -o D:\Clean     # put the results in another folder
vocals-only --help                         # every option, with examples
```

## Documentation

| Document | What is in it |
| --- | --- |
| [INSTALL.md](INSTALL.md) | Installing on Windows and macOS, ffmpeg, Demucs, **using your GPU**, checking the install, troubleshooting |
| [USAGE.md](USAGE.md) | Every option, how output files are named, recipes, exit codes, performance, limits, troubleshooting |
| [TESTING.md](TESTING.md) | How the tool is tested, including the real validation on the sample video |
| [architecture/](architecture/) | Functional and technical architecture and their decision histories |
| [openspec/](openspec/) | The specification the tool is built against |

## How well does it work?

Demucs is state of the art for separating voice from music, but it is not magic:

- Anything that is not a voice is removed — **sound effects, demo sounds and clicking** disappear together with the
  music — and a faint trace of music can remain when the music is loud or voice-like.
- Measured on the project's sample video (11 minutes of speech with synthetic music of the voice's loudness mixed in):
  the voice comes back at 10.6 dB signal-to-error against the clean original and the added music is attenuated by more
  than 11 dB, with 0.0 ms of timing difference at every checkpoint.
- Speed: on an NVIDIA RTX 5080 the 11-minute sample takes about 30 seconds (roughly 20x faster than real time). On a
  CPU expect about real time on a fast desktop and several times slower on a laptop. See [USAGE.md](USAGE.md).

## Requirements

Python 3.10 or newer, ffmpeg (with ffprobe) and Demucs (which brings PyTorch). An NVIDIA or Apple GPU is optional but
recommended. Details in [INSTALL.md](INSTALL.md).

## License

MIT, see [LICENSE](LICENSE). Demucs and ffmpeg have their own licenses.
