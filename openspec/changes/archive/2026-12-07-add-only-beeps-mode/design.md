# Design

## Context

See proposal.md. `process_file` extracts each stream to a 44.1 kHz stereo WAV, assesses it for beeps, separates it with
Demucs, restores beeps into the vocals (`beeps.restore`, which skips a beep whose band the vocals already hold),
converts back to the stream's own format (`finalize_wav`) and muxes. `check_dependencies` always resolves Demucs and
the device. `discovery.derive_output` appends `-vocals`, and recognises own outputs by that suffix.

## Goals / Non-Goals

**Goals:** a beeps-only video built from the same detector and restore code; faster and independent of Demucs; the
existing sync verification applies unchanged.

**Non-Goals:** keeping other sounds (voice plus beeps is the default mode); selecting beeps by pitch; a result when
there are no beeps.

## Decisions

1. **Silent base instead of vocals.** The beeps-only path writes an all-zero WAV of the original's exact length and
   restores the beeps into it, then continues with `finalize_wav` and the mux. Same length and alignment as the
   vocals path, so verification, offsets, tags and encoders are untouched. Alternative: synthesise clean sine beeps.
   Rejected: the restored band-limited original keeps the real beep's level, timing and timbre (as far as the band
   goes) and needs no new synthesis code.
2. **Restore without the vocals test.** `restore` gets a flag to skip the "the separation removed it" test, which
   has no meaning without a separation (the base is silent). The beep-like gate and the narrow band remain, so voices
   and music are not brought in; this is the same call that the forced mode makes.
3. **Which beeps.** With a clear verdict, only the clear pitch (`assess(...).beeps`); otherwise every beep-like pitch
   (`assess(...).recurring`), as `--keep-beeps` does. First version kept every beep-like pitch always: on the full
   sample with an injected 991 Hz timer it also kept 517 and 603 Hz tones from the sample's voice and music, so the
   result was not silent outside the beeps (-16 dB re the voice; the validation needs -40). Alternative considered:
   clear only, skipping other files; rejected by the user because it drops the weak-signs behaviour. Nothing found in any stream: `process_file` returns "skipped" before writing anything.
4. **No Demucs.** `check_dependencies` takes a flag to skip resolving Demucs and the device; `Tools.demucs` may then
   be absent and `process_file` never touches it in this mode. `cli` checks numpy up front (exit 2).
5. **Naming.** `derive_output` takes the mode's suffix (`-beeps`); own-output recognition accepts both `-vocals` and
   `-beeps` (and their `.partial` forms), so neither result is picked up as an input. Alternative: keep `-vocals`.
   Rejected: misleading, and running both modes on one video would collide and skip.
6. **Options.** `--only-beeps` joins the `--keep-beeps` / `--no-keep-beeps` mutually exclusive group (exit 2). Separation
   options are accepted and ignored in this mode, with the help text saying so.

## Risks / Trade-offs

- A pitch that is not a timer but passes the beep-like gate would be kept alone and so is easy to hear; the report
  (count and pitch) and the 4 weak files of the real library show this is rare. The user can check the count.
- Beeps that are not pure tones lose their harmonics (as in the default mode); alone, the result may sound thinner.
- A timer that the detector misses gives a skipped file, never a silent video.

## Open Questions

None that change what is built. Assumed: suffix `-beeps`; weak signs count as beeps in this mode; no result when no
beeps are found.
