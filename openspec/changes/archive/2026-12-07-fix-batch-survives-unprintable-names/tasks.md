# Tasks

## 1. Implementation
- [x] 1.1 Reconfigure stdout/stderr to `backslashreplace`; make `_say` never raise
- [x] 1.2 Discover videos with `os.walk`, skipping unreadable entries

## 2. Tests
- [x] 2.1 `tests/test_batch_resilience.py`: cp1252 emoji, `_say` fallback, unexpected exception isolation, discovery
- [x] 2.2 Full `pytest` including the real sample validation

## 3. Documentation and gates
- [x] 3.1 Update architecture references and histories
- [x] 3.2 Post-apply gate: `python scripts/check_architecture_docs.py --change fix-batch-survives-unprintable-names --stage post-apply`
