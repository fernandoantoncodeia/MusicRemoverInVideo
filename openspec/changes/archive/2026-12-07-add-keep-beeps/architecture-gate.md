# Architecture gate record: add-keep-beeps

## stage: design-alignment
outcome: passed
note: specs and design reconciled against the references before tasks.
- history: functional 2026-12-07 — Opt-in `--keep-beeps` restores timer beeps
  interpretation: added the capability theme "Keeping timer beeps" to the functional reference and the optional step to its diagram.
- history: technical 2026-12-07 — Beep detection on the original, confirmed against the vocals, restored band-limited
  interpretation: amended "Per-file pipeline" step 3 in place and added `beeps.py` and its link to the technical diagram.

## stage: design-alignment
outcome: passed
note: re-run after the design changed from opt-in to automatic assessment; specs and design reconciled against the references again.
- history: functional 2026-12-07 — Beeps are judged per video: automatic when clear, a warning when unsure
  interpretation: replaced the theme "Keeping timer beeps" in place and added the assessment node to the functional diagram.
- history: technical 2026-12-07 — Two-stage beep handling: assessment on the original, vocals test at restore
  interpretation: amended "Per-file pipeline" step 3 in place and relabelled the `beeps.py` link in the technical diagram.

## stage: post-apply
outcome: passed
note: reconciled against what was implemented; the verdict thresholds changed during apply, on evidence from 27 real videos. Full pytest (66 passed, 1 opt-in skipped) and the real-engine with-beeps validation passed.
- history: technical 2026-12-07 — Beep verdict thresholds set from the real library
  interpretation: amended the assessment and restore paragraph of "Per-file pipeline" in place (beep-like gate, grid rule, levels).
