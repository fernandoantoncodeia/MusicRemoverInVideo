# Architecture gate record: fix-sync-check-decoded-output

## stage: design-alignment
outcome: passed
note: recorded retroactively with the post-apply stage; no design artifact (a bug fix), the existing decoded-length decision is extended to the written file.
- history: technical 2026-12-07 — Sync check measures the written audio by decoding it
  interpretation: amended "Per-file pipeline" step 5 in place.

## stage: post-apply
outcome: passed
note: reconciled against what was implemented; both failing files now pass and the full suite passed.
- history: technical 2026-12-07 — Sync check measures the written audio by decoding it
  interpretation: amended "Per-file pipeline" step 5 in place.
