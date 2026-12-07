# Architecture gate record: add-only-beeps-mode

## stage: design-alignment
outcome: passed
note: specs and design reconciled against the references before tasks.
- history: functional 2026-12-07 — `--only-beeps`: a video whose only sound is its timer beeps
  interpretation: added the capability theme "Beeps only", amended naming and own-output recognition in place, added the beeps-only node to the functional diagram.
- history: technical 2026-12-07 — Beeps-only path: silent base plus the same restore, no Demucs
  interpretation: amended "Per-file pipeline" step 3 and "Output naming and discovery" in place.

## stage: post-apply
outcome: passed
note: reconciled against what was implemented; the real full-sample validation exposed that keeping every beep-like pitch let stray tones in, so the rule changed (clear pitch only when one exists) with the user's decision, and spec, design and references were updated. Full pytest (77 passed, 1 opt-in skipped) passed.
- history: functional 2026-12-07 — `--only-beeps` keeps the clear timer's pitch alone when there is one
  interpretation: amended the "Beeps only" theme in place (clear pitch alone, else every beep-like pitch).
