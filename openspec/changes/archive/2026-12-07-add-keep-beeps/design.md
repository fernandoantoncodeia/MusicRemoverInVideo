# Design

## Context

See proposal.md for motivation. Today `process_file` extracts each audio stream to a 44.1 kHz stereo 16-bit WAV, runs
Demucs per segment, joins the vocals (`separate_stream` -> `<label>-vocals-44k.wav`), then `finalize_wav` converts to
the stream's own rate and exact sample count and the mux writes the result. The package is standard-library only;
numpy is already installed with Demucs (extra `separation`).

Evidence from the real file `10_CG_WEIGHTED ABS.mkv` (740 s): the beeps are a ~991 Hz tone (about 1000 Hz), 0.2-0.7 s
long, RMS about 0.3 (-10 dBFS), starting every 20 s (63.04 s, 83.05 s, 123.04 s ...), sometimes split into two parts by
louder sound. A plain "one dominant spectral peak" test also fires on short (<0.15 s) low-pitched fragments at 300-600 Hz
that come from music and voice, so peak purity alone is not a safe detector.

## Goals / Non-Goals

**Goals:**
- Restore timer beeps without restoring music, with no effect on length, sync or the rest of the pipeline.
- Automatic when the evidence is clear, silent-but-warned when it is not, always overridable; observable (count and pitch reported); bounded memory on long videos.

**Non-Goals:**
- Cues other than near-pure tones; manual pitch selection; a model-based sound-event detector.

## Decisions

0. **Two stages: assess before separation, confirm after.** The assessment runs right after extraction, on the
   original WAV alone (the vocals do not exist yet), and yields `clear`, `weak` or `none`. Clear turns restoration on;
   weak records a warning for the end of the run; none does nothing. Restoration, when on, still applies the vocals
   test of decision 3 so only what the separation removed comes back. Alternatives considered: assess after
   separation (would allow the vocals test in the verdict, but cannot save work and delays the decision to when the
   files are already written) and ask the user per file (breaks unattended batches). Classification, with its
   thresholds as named constants: a pitch is *beep-like* when it has at least 3 tones (3 %) and at least 70 % of them
   are *strong* (150 ms or longer, RMS at least 0.07; 0.1 missed a timer at half volume and below 0.07 the weak list filled with music); *clear* = a beep-like pitch with at least 5 strong tones on one
   regular grid (period 5-120 s found from the gaps between starts, tolerance 50 ms) making up at least 40 % of the
   pitch's tones; *weak* = any other beep-like pitch; *none* otherwise. Evidence (27 videos of `D:\Sports\0_Abs`,
   recorded during apply): real timers had 14-61 tones on the grid (991, 883 and 431 Hz); the other pitches had at
   most 7. A first version (60 % of starts on a grid from 1 s, no beep-like gate) picked a 517 Hz music pitch over the
   991 Hz timer and flagged 22 of 26 files as weak; the strong-share gate and the on-grid count fixed both, leaving 6
   clear (4 distinct timers; two files are the same video), 4 weak, 17 none. The regular grid is what tells a timer from music: in `10_CG_WEIGHTED ABS.mkv`
   the beeps start at 63.04, 83.05, 123.04, 143.14 s and so on. `--keep-beeps` skips the verdict; `--no-keep-beeps`
   skips the whole stage.
1. **Detect on the original 44.1 kHz WAV, confirm against the separated vocals.** A candidate is a run of STFT frames
   (2048 samples, hop 512, Hann) in which the strongest bin between 300 Hz and 8 kHz, with its two neighbours each side,
   holds at least 60 % of the frame's energy and the frame RMS is at least 0.02. Runs whose pitch moves by more than two
   bins are split; runs separated by at most 60 ms at the same pitch are merged; runs shorter than 100 ms or longer than
   3 s are dropped. Alternative considered: detect only on the original, with no vocals check. Rejected: the prototype
   shows voice and music fragments pass the purity test; the vocals check removes anything the separation kept (a voice
   at the same pitch is, by construction, in the vocals).
2. **Recurrence.** Candidate pitches are clustered within 3 %; a cluster is a beep pitch only with at least 3 candidates
   (the same timer beeps every set). Isolated tones are never restored. Alternative: a fixed pitch window around 1 kHz.
   Rejected: other videos use other pitches.
3. **"Removed by the separation" test.** For each candidate, the energy in the pitch's band (pitch +/- 60 Hz) of the
   vocals during the run must be at least 10 dB below the same energy in the original; otherwise the sound is already
   in the result and is skipped.
4. **Isolation.** The added sound is the original, band-passed to pitch +/- 60 Hz with an FFT mask over the run plus 50 ms
   of context each side (cropped after filtering so the filter has no edge effect), faded in and out over 10 ms, per
   channel, then added to the vocals and clipped to 16-bit. Alternative: add the whole original during the beep.
   Rejected: brings back about half a second of music at every beep. Harmonics of a non-sine beep are not restored
   (the beep keeps its pitch and rhythm, loses some brightness); this is the stated trade-off.
5. **Where it runs.** A new step in `separate_stream`'s caller, after the segments are joined and before
   `finalize_wav`, working on two same-length 44.1 kHz WAVs (original, vocals). Because both have identical length and
   alignment, nothing can move and the existing sync verification stays valid unchanged. The module is
   `src/vocals_only/beeps.py` with pure functions (`find_candidates`, `select_beeps`, `restore`) so tests need no ffmpeg.
6. **Memory.** The original is read in blocks of about 60 s for the STFT features (a few numbers per frame are kept);
   restoration reads only the windows around the beeps. Peak memory does not grow with the video length.
7. **Dependency.** numpy is imported lazily inside `beeps.py`. With `--keep-beeps`, `cli.py` checks it up front and
   exits 2 naming it, so no file is touched. With no flag, a missing numpy skips the assessment with one warning
   (users without the `separation` extra are not broken). With `--no-keep-beeps` it is never imported. Giving both
   flags is a usage error (exit 2) raised by the argument parser.
8. **Reporting and the end-of-run warning.** `process_file` logs "kept N beeps at F Hz" (and, in automatic mode, that
   it was automatic and `--no-keep-beeps` turns it off), or "no beeps found" when forced. A `weak` verdict returns a
   `BeepWarning(file, pitch, count)` that `cli.py` collects across the batch and prints after the summary; the exit
   status is untouched.

## Risks / Trade-offs

- Automatic mode changes a default: a clear-pattern video now differs from before. Mitigations: the announcement names `--no-keep-beeps`; the verdict needs 5 regular, loud, long beeps; a false positive restores a faint band-limited tone, not music.
- The assessment costs one pass over the original (a few seconds per video), run on every video unless `--no-keep-beeps`.
- Regularity could miss timers with irregular intervals (they land in `weak`, hence warned, never silent).
- A sustained, very pure synthetic music note that recurs might be restored: bounded by recurrence, duration limit,
  the vocals test and the narrow band (its effect is a faint tone, not music). Mitigation: report count and pitch; the
  thresholds are constants in one place; the real files in `D:\Sports\0_Abs` are checked during apply.
- Beep masked by a voice at the same moment: restored beep plus voice, which is the wanted result.
- Thresholds tuned on one file: the task list requires running the detector over the user's other videos and over
  the sample, and a synthetic test matrix (pitch, level, music, voice-like noise) in the regression suite.

## Open Questions

None that change what is built. Assumed and recorded: option names `--keep-beeps` / `--no-keep-beeps`; band half-width 60 Hz;
minimum three recurrences for a beep, five regular ones for `clear`; the numbers of the verdict are starting values to be
tuned on the real files during apply.
