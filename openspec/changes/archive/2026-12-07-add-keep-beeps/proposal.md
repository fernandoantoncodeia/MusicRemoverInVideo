# Proposal

## Why

Interval and workout videos mark the start and end of each set with a short, pure-tone beep (about 1 kHz). Demucs
classifies a beep as "not a voice", so the vocals-only result loses the timer cues. In videos that hold only music
and beeps (for example `10_CG_WEIGHTED ABS.mkv`, a beep roughly every 20 s) the result is silent and useless.

## What Changes

- Each video is assessed for a timer-beep pattern before separation. A clear pattern turns beep keeping on
  automatically: the tool finds the beeps in the original audio and mixes them back into the vocals-only audio. Weak
  signs leave it off and add a warning at the end of the run naming the file. No sign changes nothing.
- New options `--keep-beeps` (force on, skipping the judgement) and `--no-keep-beeps` (force off, no analysis).
  **Default behaviour change:** a video with a clear beep pattern now gets its beeps back without any option.
- A beep is a short, loud, almost pure tone that recurs at the same pitch in the file and that the separation removed.
  Only a narrow band around the beep's pitch, only during the beep, is taken from the original, so the music around it
  stays out.
- The run reports how many beeps were kept per audio stream (and how many candidates were rejected), so the user can
  judge the result.
- `--help`, README, USAGE, INSTALL and TESTING document the options. The analysis needs numpy (already part of the
  `separation` extra). Forced on without numpy: the tool says so before touching any file. Automatic mode without
  numpy: the analysis is skipped with one warning.
- Out of scope: other cue sounds (whistles, bells with rich harmonics; spoken countdowns are already kept as voice)
  and tuning the beep pitch by hand.

## Capabilities

### New Capabilities
- `beep-preservation`: detecting timer beeps in the original audio and restoring them, isolated from the music, into
  the vocals-only audio without disturbing sync.

### Modified Capabilities

(none: the vocals-only processing capability is still part of the unarchived change `add-vocal-only-video-cli`, so
this change builds on it as a new capability instead of amending it.)

## Impact

- Code: `src/vocals_only/beeps.py` (new), `pipeline.py` (assessment before separation, restore between joining the
  segments and matching the original length), `cli.py` (options, dependency check, end-of-run warning), `tests/`, `scripts/validate_sample.py`.
- Docs: README, USAGE, INSTALL, TESTING, `--help`; architecture references and histories.
- Dependencies: numpy is imported only when the analysis runs (not with `--no-keep-beeps`).
