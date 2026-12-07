# Design

## Context

`_run_jobs` printed each file's name before its `try`, so a print failure escaped the batch loop. Child processes
already run with UTF-8 and `errors="replace"`; only the tool's own streams were exposed. `Path.rglob` can raise on an
unreadable folder.

## Decisions

1. **`backslashreplace` on stdout/stderr** at startup (`reconfigure`), keeping the console's encoding: the file name stays
   identifiable (`\U0001f525`) and nothing is lost. Alternative: force UTF-8; rejected, it garbles cp1252 terminals.
2. **`_say` never raises**: its own `UnicodeEncodeError`/`OSError` fallback, for streams that cannot be reconfigured.
3. **`os.walk`** for discovery: unreadable folders are skipped silently by default.
4. The per-file `except Exception` stays the isolation boundary; `KeyboardInterrupt` still stops the run on purpose.

## Risks

- A skipped unreadable folder is not reported. Acceptable: nothing in it could have been read.
