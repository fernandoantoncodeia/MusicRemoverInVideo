# Proposal

## Why

Some videos are only useful for their timer: the user wants the set start/end beeps to play over their own music, and
no voice or other sound at all. Today the tool always keeps the vocals; beeps come back only on top of them.

## What Changes

- New option `--only-beeps`: the written video keeps the original picture and its audio holds only the timer beeps
  (silence elsewhere): no voices, no music. Results are named `<name>-beeps<ext>`.
- The mode needs no separation, so it does not start Demucs or use the GPU, needs no Demucs install, and is much faster.
  It needs ffmpeg and numpy.
- It keeps the pitch of a clear timer when there is one; when there is none it keeps every beep-like pitch found (what
  `--keep-beeps` does): asking for beeps only is the explicit decision that the automatic judgement otherwise makes.
- A video in which no beeps are found is skipped with a message and no result is written (a silent video helps nobody).
- `--only-beeps` cannot be combined with `--keep-beeps` or `--no-keep-beeps` (usage error, exit 2); `--model`,
  `--device`, `--segment-minutes` and `--demucs-cmd` have no effect in this mode.
- Own results named `-beeps` are never selected as inputs, like `-vocals` ones.
- `--help`, README, USAGE, INSTALL and TESTING document it.

## Capabilities

### New Capabilities
- `only-beeps-output`: writing a video whose audio holds only the timer beeps of the original.

### Modified Capabilities

(none: it builds on `beep-preservation`, whose requirements stay as they are.)

## Impact

- Code: `cli.py` (option, conflicts, dependency check without Demucs), `discovery.py` (`-beeps` naming and own-output
  recognition), `pipeline.py` (beeps-only path), `beeps.py` (restore without the vocals test), `tools.py` (dependencies
  without Demucs), tests, `scripts/validate_sample.py`.
- Docs: README, USAGE, INSTALL, TESTING; architecture references and histories.
