# Proposal

## Why

The reassessment of a real log (628 videos) showed the attention limit (1.6 groups per 30 s) and the pitch floor (750 Hz)
wrongly kept 16 of 22 Caroline Girvan videos at "weak": Tabata/HIIT timers beep every 10 s (3.3 groups per 30 s, 280-440
beeps at 1000 Hz), and her Strong & Lean series uses a 587 Hz timer. Her beeps are known to be real cues.

## What Changes

- Attention cap raised from 1.6 to 4 groups per 30 s of audio (interval timers); the 12-group floor and the median group size stay.
- Pitch floor for the vote path lowered from 750 Hz to 550 Hz (music-like groups seen sit at 345-495 Hz).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities
- `beep-preservation`: criteria for the assessment verdict, attention limit.

## Impact

- Code: constants in `src/vocals_only/beeps.py`; docs: USAGE, architecture technical reference and history.
- Two HIIT it Hard videos (587 Hz, a beep every ~6 s, about 5 groups per 30 s) remain weak and can be forced with `--keep-beeps`.
