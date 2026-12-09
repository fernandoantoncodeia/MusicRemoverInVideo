# Proposal

## Why

A real run over 2005 videos (`allsports.log`) reported "possible timer beeps ... not kept" for 640 files, including
every "The 21 Day MetaShred" video and about 345 of 365 "Caroline Girvan" videos, whose timers do beep after each
exercise. The verdict required 5 beeps on one strict time grid (50 ms). Those timers are dropped by hand, about every
20 s give or take a second, so they fail the grid while being, measurably, one steady synthesised tone (1000 Hz, spread
under 3 Hz, level spread about 10 %, 77-95 % of their tones loud and long). Voice and music tones at the same pitch
drift 7-22 Hz and vary in level.

## What Changes

- The verdict is a vote of five independent mechanisms (pure, tonal, steady, spread, rhythm) instead of one grid test.
- A pitch is eligible only if it recurs and most of its tones are loud and long (as before); a clear timer then has
  either a strict time grid (as before) or 4 of 5 votes and at least 12 tones.
- Beep pitch is measured below one FFT bin (parabolic interpolation), which is what makes the `tonal` vote possible.
- New `scripts/reassess_log.py` re-assesses every "not kept" video of a past log (detection only) and lists the ones
  that would now be kept, to redo with `--overwrite`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities
- `beep-preservation`: criteria for the assessment verdict.

## Impact

- Code: `src/vocals_only/beeps.py` (`find_candidates`, `votes`, `assess`, `assess_wav`), `scripts/reassess_log.py`,
  `tests/test_beeps.py`.
- Docs: README/USAGE/TESTING wording on "regular", architecture references and histories.
- Behaviour: videos previously "weak" with a steady one-pitch timer are now kept automatically.
