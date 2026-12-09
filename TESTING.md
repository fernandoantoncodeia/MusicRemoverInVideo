# Testing

Two layers, both run by a plain `pytest`.

## 1. Regression tests (seconds)

`tests/` — unit tests (discovery, output naming, ffprobe parsing, codec table, segment planning, CLI help) and
end-to-end tests that build small videos with ffmpeg and run the real pipeline with a **fake Demucs**
(`tests/fixtures/fake_demucs.py`, which passes the audio through as "vocals"). They cover the video copied untouched,
sync with an audio start offset, long audio in segments, several audio streams and tags, other containers, no-audio
files, existing outputs, failures and Ctrl-C leaving nothing behind, a bad file inside a batch, folders, recursion,
`--output-dir`, `--output-file`, `--dry-run`, missing ffmpeg, and paths with spaces and non-ASCII characters. Timer beeps have their own tests:
`tests/test_beeps.py` (synthetic audio: regular timers at several pitches and levels give a clear verdict, so do identical beeps at irregular times (the vote), few odd tones and drifting, uneven tones
are weak, music, voice-like harmonics, clicks and lone tones are none, restoration touches only the beep band, with
faded edges and unchanged length) and `tests/test_beeps_e2e.py` (the pipeline and command line with a Demucs stand-in
that removes the tone: automatic keeping, the end-of-run warning, both flags, missing numpy; and `--only-beeps` with no
separation engine at all: only the beeps remain, a video without beeps is skipped, `-beeps` naming and reruns, option
conflicts).

## 2. Real validation on the sample video (about 90 s on a GPU)

`scripts/validate_sample.py`, run by `tests/test_sample_validation.py`. It runs the **real tool with a real Demucs**
on `sample/10_Min_Bis and Tris.mp4` and compares the **original** with the **transformed** video, in four scenarios:

| Scenario | Input | What must hold |
| --- | --- | --- |
| `as-is` | the sample itself | video stream bit-identical; same audio streams, rates, channels, tags; output decodes cleanly; audio start and end unchanged; voice lines up at 5 probe points across the file with no drift; the voice is kept (signal-to-error ≥ 15 dB) |
| `with-music` | the sample with deterministic synthetic music (chords, bass, drums) mixed in at the voice's loudness | same structure and sync checks against what the tool was given; against the **clean original**: the voice comes back (≥ 8 dB signal-to-error) and the error left is ≥ 9 dB below the injected music |

| `with-beeps` | the with-music mix plus a 1 kHz, 0.4 s beep every 20 s, processed **with no beep option** | the same structure and sync checks; the tool announces the timer by itself; every beep is back (energy near 1 kHz at least 30 % of the mix's in each beep window); the music is still removed outside the beeps (same thresholds as with-music) |

| `only-beeps` | the with-beeps mix through `--only-beeps` (no Demucs) | the same structure checks and audio start/end; every beep is back; everything outside the beeps at least 40 dB below the voice (measured −156 dB: true silence) |

The with-music scenario exists because the sample itself holds almost no music (removing it changes the audio by only
−37 dB), so on its own it cannot prove that music is removed. Mixing in music of known content gives a ground truth.
The thresholds sit about 2 dB under the measured values (voice 10.6 dB, music 11.3 dB), as regression guards: a change
that makes separation or sync worse fails the run. The mixed file is re-encoded by ffmpeg, which moves its audio by
about 5 ms against the original; that fixture shift is measured and taken out of the comparison.

Run it by itself, with a report:
```
python scripts/validate_sample.py --report report.json
python scripts/validate_sample.py --excerpt 120        # first 2 minutes only: a quick look, not the gate
```

Requirements: ffmpeg, numpy and a working Demucs (the Python running the test must have Demucs, or set
`VOCALS_ONLY_DEMUCS_CMD`). If Demucs is missing the test **fails** rather than skipping, so the real check cannot be
switched off by accident. Switch it off on purpose with:

| Want | Do |
| --- | --- |
| everything, the default | `pytest` |
| fast loop, no real validation | `pytest -m "not sample"` |
| skip it on a machine without the sample or Demucs | set `VOCALS_ONLY_SKIP_SAMPLE=1` |

**Rule for this project:** the full `pytest` (including the real validation) is run on every software change.

## Manual smoke test

`VOCALS_ONLY_REAL_DEMUCS=1 pytest tests/test_real_demucs.py` runs a tiny generated video through the real Demucs.
