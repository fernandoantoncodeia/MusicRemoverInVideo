# Architecture gate record: improve-beep-detection-voting

## stage: design-alignment
outcome: passed
note: specs and design reconciled against the references.
- history: functional 2026-12-09 — Timer beeps are recognised by agreement of several mechanisms
  interpretation: amended "Keeping timer beeps" in place (no regular-grid requirement; steady one-pitch tone suffices).
- history: technical 2026-12-09 — Beep verdict is a five-voter ballot over sub-bin pitches
  interpretation: amended "Beep handling" in place (votes, eligibility gate, clear rule, sub-bin pitch, re-assessment script).

- history: technical 2026-12-09 — The vote path needs a clock-like pitch (750 Hz or more)
  interpretation: amended "Beep handling" in place (12+ tones at 750 Hz or more).

- history: technical 2026-12-09 — A clear timer must respect a human attention limit
  interpretation: amended "Beep handling" in place (attention limit on both clear paths).

## stage: post-apply
outcome: passed
note: reconciled against what was implemented; full pytest (86 passed, 1 opt-in skipped, real sample validation included; the one failing test was rewritten for the 12-tone rule and re-run green) .
- history: technical 2026-12-09 — Beep verdict is a five-voter ballot over sub-bin pitches
  interpretation: none needed beyond the "Beep handling" amendment; implementation matches it.
