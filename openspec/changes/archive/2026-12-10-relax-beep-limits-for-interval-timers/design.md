# Design

## Decisions

1. **Cap 4.0 groups per 30 s.** Measured: continuous-workout timers 0.7-1.1; Tabata (20 s work, 10 s rest) about 3.3. A tone every 4 s (7.5 groups) stays weak (test kept).
2. **Floor 550 Hz.** Girvan's real timers measured 587 and 1000 Hz; steady low groups judged music were 339-494 Hz.
3. Not waived by a full 5/5 vote: a regular synthetic tone every few seconds scores 5/5 too, and the cap exists to stop that.

## Risks

- A steady music tone at 550-750 Hz or one group per 8 s now passes; the other votes (pitch precision, level, spread) still apply.
