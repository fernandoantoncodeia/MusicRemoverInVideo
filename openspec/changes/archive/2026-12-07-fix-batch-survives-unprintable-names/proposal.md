# Proposal

## Why

A real run over 2005 videos (`vocals-only D:\Sports -r >allsports.log`) died at file 122: its name contains an emoji,
and printing the progress line to a redirected cp1252 stdout raised `UnicodeEncodeError` outside the per-file error
handling. The whole batch stopped, with no summary.

## What Changes

- Console output is code-page safe: characters the console cannot encode are written as `\UXXXXXXXX` escapes.
- Reporting a file can never fail it or the batch (the print helper does not raise).
- Folder discovery skips unreadable folders and entries instead of aborting.
- Any unexpected error in one file is already recorded as that file's failure and the batch continues (now covered by a test).

## Capabilities

### New Capabilities
- `batch-resilience`: one file, name or folder never stops a batch.

### Modified Capabilities

(none)

## Impact

- Code: `cli.py` (`_configure_streams`, `_say`), `discovery.py` (`find_videos` via `os.walk`), tests
  (`tests/test_batch_resilience.py`).
- Docs: technical architecture reference and history.
