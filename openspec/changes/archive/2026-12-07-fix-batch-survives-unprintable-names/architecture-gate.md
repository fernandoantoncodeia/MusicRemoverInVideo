# Architecture gate record: fix-batch-survives-unprintable-names

## stage: design-alignment
outcome: passed
note: specs and design reconciled against the references.
- history: functional 2026-12-07 — One file, name or folder never stops a batch
  interpretation: amended "Reporting" in place with the batch-resilience rule.
- history: technical 2026-12-07 — Console output is code-page safe; one file can never stop the batch
  interpretation: amended "Runtime" in place (code-page safe streams, os.walk discovery).

## stage: post-apply
outcome: passed
note: reconciled against what was implemented; full pytest (81 passed, 1 opt-in skipped) and the real sample validation passed.
- history: technical 2026-12-07 — Console output is code-page safe; one file can never stop the batch
  interpretation: none needed beyond the Runtime amendment; implementation matches it.
