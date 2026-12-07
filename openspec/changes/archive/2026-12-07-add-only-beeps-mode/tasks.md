# Tasks

## 1. Detection reuse and restore without a vocals test
- [x] 1.1 Add a flag to `beeps.restore` that skips the vocals-band test; keep the default behaviour
- [x] 1.2 Add a helper that writes an all-zero 44.1 kHz stereo WAV of a given length

## 2. Pipeline, naming and dependencies
- [x] 2.1 Add `only_beeps` to `Options`; in `process_file`, per stream: extract, assess, build the silent base, restore every recurring beep, finalize; skip the file before writing when no stream has beeps
- [x] 2.2 Let `check_dependencies` skip Demucs and the device when beeps-only; make `Tools.demucs` optional and never touch it in this mode
- [x] 2.3 `derive_output`/`plan_jobs`: `-beeps` suffix in this mode; recognise `-vocals` and `-beeps` (and `.partial`) results as own outputs, also for the dry run

## 3. CLI
- [x] 3.1 Add `--only-beeps` to the mutually exclusive group with `--keep-beeps` / `--no-keep-beeps`; check numpy up front (exit 2); say in `--help` which options it ignores; add an example

## 4. Tests
- [x] 4.1 Unit tests: restore without the vocals test onto a silent base (only the beep band, length unchanged); zero WAV helper; own-output recognition and naming for `-beeps`
- [x] 4.2 End-to-end tests (Demucs stand-in that fails if called): result silent except at the beeps, sync check passes, several streams, weak signs kept without a warning, no-beeps file skipped with exit 0 and no result, `-beeps` naming and rerun, option conflicts exit 2, no Demucs installed still works, missing numpy exits 2
- [x] 4.3 Real-engine validation: add an `only-beeps` scenario to `scripts/validate_sample.py` (sample + music + beeps: beeps back, everything else at least 40 dB below the voice, in sync) and run the full `pytest`

## 5. Documentation and gates
- [x] 5.1 Update README, USAGE, INSTALL (Demucs not needed), TESTING and the `--help` text
- [x] 5.2 Post-apply gate: reconcile the architecture references with what was built, record it, run `python scripts/check_architecture_docs.py --change add-only-beeps-mode --stage post-apply`
