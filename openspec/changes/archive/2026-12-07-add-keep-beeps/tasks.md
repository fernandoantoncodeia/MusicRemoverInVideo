# Tasks

## 1. Detection, assessment and restoration module
- [x] 1.1 Create `src/vocals_only/beeps.py` with the thresholds as named constants and numpy imported lazily
- [x] 1.2 Candidate detection: block-wise STFT (2048/512), purity and RMS test, run building with pitch splitting, gap merge (60 ms) and 100 ms-3 s duration limits
- [x] 1.3 Pitch clustering (3 %) and minimum three recurrences
- [x] 1.4 Assessment: classify a stream as clear, weak or none (count, duration, level, regular start-time grid) from the original alone, returning pitch and count
- [x] 1.5 Vocals-band test (at least 10 dB below the original) applied at restore time
- [x] 1.6 Restore: FFT band-pass (pitch +/- 60 Hz) per channel with context cropping, 10 ms fades, add to vocals with 16-bit clipping, in place on a same-length WAV
- [x] 1.7 Return a report (count, pitch, rejected candidates) for logging

## 2. Pipeline and CLI
- [x] 2.1 Add a beep mode (auto, on, off) to `Options`; run the assessment after extraction (auto), restore after the segments are joined and before `finalize_wav`; log the report per stream, announcing automatic activation and `--no-keep-beeps`
- [x] 2.2 Return a weak-signs warning (file, pitch, count) from `process_file`; collect them in `cli.py` and print them after the summary without changing the exit status
- [x] 2.3 Add `--keep-beeps` and `--no-keep-beeps` (mutually exclusive, exit 2) with `--help` text and examples; check numpy up front when forced on, and warn once and skip the assessment in auto mode
- [x] 2.4 Confirm `--dry-run` and `--no-keep-beeps` never import numpy or run analysis

## 3. Tests
- [x] 3.1 Unit tests on synthetic signals: beeps over chord music (several pitches and levels), voice-like harmonic noise at the beep pitch, a lone tone, a beep split by loud noise, a beep at the file edges
- [x] 3.2 Unit tests of the assessment: clear (regular timer), weak (3-4 tones; many irregular tones), none (music only, voice only)
- [x] 3.3 Unit test of isolation: music energy outside the band is at least 20 dB below the music level and the edges have no click
- [x] 3.4 End-to-end tests with a Demucs stand-in that drops tones: auto restores on clear, warns at the end on weak with exit 0, `--keep-beeps` forces, `--no-keep-beeps` leaves the plain result, both flags exit 2, missing numpy (forced exit 2; auto warns once); length and sync check pass in every mode
- [x] 3.5 Real-engine validation: add a beeps scenario to `scripts/validate_sample.py` (known regular beeps mixed into the sample: auto-detected, restored, in sync, music still removed) and run the full `pytest`
- [x] 3.6 Run the assessment over `D:\Sports\0_Abs` (starting with `10_CG_WEIGHTED ABS.mkv`), review the verdicts, counts and pitches per file, and tune the clear/weak constants only with the evidence recorded in the design

## 4. Documentation and gates
- [x] 4.1 Update README, USAGE, INSTALL (numpy requirement), TESTING and the `--help` text
- [x] 4.2 Post-apply gate: reconcile the architecture references with what was built, record it in `architecture-gate.md`, run `python scripts/check_architecture_docs.py --change add-keep-beeps --stage post-apply`
- [x] 4.3 Record the retroactive fix already made outside OpenSpec (the sync check measures the decoded output instead of the container's rounded MKV length) in a small change before the session ends
