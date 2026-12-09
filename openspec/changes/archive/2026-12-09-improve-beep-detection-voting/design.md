# Design

## Context

Evidence from `allsports.log` and 32 real videos analysed tone by tone (pitch refined below one bin, level, interval):

| Group | tones | loud+long share | pitch spread | level spread | gaps within 10 % |
| --- | --- | --- | --- | --- | --- |
| Caroline Girvan / MetaShred timer (1000 Hz) | 25-400 | 0.77-0.95 | 0-3 Hz | 0.07-0.14 | 0.03-0.97 |
| voice/music groups at other pitches | 10-340 | 0.12-0.67 | 7-22 Hz | 0.12-0.37 | 0.05-0.4 |

Only the first two columns separated everything in the old code; pitch spread separates cleanly and is new. The strict
grid is the one column real timers fail.

## Decisions

1. **Vote, no single gate.** `pure` (loud and long share >= 70 %), `tonal` (>= 80 % of tones within 3 Hz of the
   median), `steady` (robust level spread <= 0.25), `spread` (tones in >= 3 of 10 equal slices of the video), `rhythm`
   (strict grid, or >= 50 % of the gaps fit one interval within 10 %, allowing a skipped beep). Alternative: lower the
   grid tolerance; rejected, human-timed beeps have no fixed tolerance.
2. **`pure` stays a precondition** (the old beep-like gate): quiet or short tones never get a verdict, as before, so
   the change can only upgrade pitches that were already weak.
3. **Clear = strict grid (old rule, any count >= 5) or >= 4 votes with >= 12 tones and pitch >= 750 Hz.** Clock timers beep above 750 Hz; a steady lower tone is most likely music (e.g. a 494 Hz group in a real video), so below it only the old strict grid applies. Two real files with 5-6 stray
   tones scored 4 votes; the smallest real timer seen has 25 tones.
4. **Attention limit** (user rule): a person can attend to about one group of 3-5 beeps per 30 s at most. Beeps
   under 3 s apart form a group; more than 1.6 groups per 30 s (floor 12 groups) or a median group above 8 beeps
   vetoes a clear verdict. Real timers measured 0.7-1.1 groups per 30 s, groups of 4-7. Beeps every 20 s (the sample
   validation's timer) are 1.5, inside the limit.
5. **Sub-bin pitch** by a parabola on the log power of the peak bin and its neighbours, median per beep.
5. **Robust spreads** (1.4826 MAD / median): one beep under speech must not break a vote.
6. **Re-evaluation is a script**, not a flag: the vocals of an existing output cannot be re-mixed, so the useful answer
   is the list of videos to redo with `--overwrite`.

## Risks

- A steady synthetic note repeated through music passes every vote and is restored; only a 60 Hz band around it is
  added, only where the separation removed it. Accepted.
- Pitches report as 1000 Hz rather than 991 Hz (the old value was the bin centre).
