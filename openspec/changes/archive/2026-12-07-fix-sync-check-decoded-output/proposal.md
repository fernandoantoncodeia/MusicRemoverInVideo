# Proposal

## Why

Two real MKV videos failed with "end differs from the original by 42.0 ms (allowed 26.0 ms)" although their audio was
correct. MKV does not store an audio length; ffprobe reports a rounded `DURATION` tag that ends on a packet boundary
(740.589 s declared for audio that decodes to 740.577 s, the original being 740.566 s).

## What Changes

- The post-mux sync check measures each written audio stream by decoding it, instead of trusting the container's
  declared length. (Recorded retroactively: the fix was made directly, then reviewed here.)

## Capabilities

### New Capabilities
- `output-sync-verification`: how the written video is checked against the original's audio start and end.

### Modified Capabilities

(none)

## Impact

- Code: `src/vocals_only/pipeline.py` (`decoded_length`, `verify_sync`, `process_file`).
- One extra decode pass over the written audio per file (seconds).
