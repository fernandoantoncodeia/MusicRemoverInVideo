# Tasks

## 1. Implementation
- [x] 1.1 Sub-bin pitch in `find_candidates`; `votes`, `on_grid`, `rhythm_share`; vote-based `assess` with duration
- [x] 1.2 `scripts/reassess_log.py`

## 2. Tests
- [x] 2.1 `tests/test_beeps.py`: irregular identical beeps clear, drifting tones weak, votes, rhythm share
- [x] 2.2 Real files: MetaShred (8/8) and Caroline Girvan sample re-assessed clear; other weak groups unchanged
- [x] 2.3 Full `pytest` including the real sample validation

## 3. Documentation and gates
- [x] 3.1 README, USAGE, TESTING, architecture references and histories
- [x] 3.2 Post-apply gate: `python scripts/check_architecture_docs.py --change improve-beep-detection-voting --stage post-apply`
