# Architecture gate record: add-vocal-only-video-cli

## stage: design-alignment
outcome: passed
note: recorded retroactively, once the architecture documents were created (they did not exist when the change was designed); specs and design reconciled against the references.
- history: functional 2026-12-06 — Standalone command-line tool that keeps only the vocals
  interpretation: added the themes "Purpose and users" and the capabilities list to the functional reference.
- history: functional 2026-12-06 — Result naming: always a `-vocals` suffix
  interpretation: amended in place under "Planning results".
- history: technical 2026-12-06 — Python package driving ffmpeg and Demucs as subprocesses
  interpretation: added the "Runtime" theme and the component diagram to the technical reference.
- history: technical 2026-12-06 — Lossless WAV round trip with exact sample counts
  interpretation: added "Per-file pipeline" and "Sync mechanics".

## stage: post-apply
outcome: passed
note: reconciled against what was implemented, including decisions made during apply; validation on the real sample and the full test run passed.
- history: functional 2026-12-06 — Sync defined on start and end positions
  interpretation: amended the sync rule under "Removing the music from one video" and the spec wording to match.
- history: technical 2026-12-06 — Verify on start and end positions
  interpretation: amended "Per-file pipeline" step 5 and "Sync mechanics".
- history: technical 2026-12-06 — CUDA 12.8 PyTorch for the RTX 5080
  interpretation: added "Environment facts".
- history: functional 2026-12-06 — Real validation on the sample video on every change
  interpretation: added "Verification as a product capability" and the "Testing" theme.
