# output-sync-verification Specification

## Purpose

Makes the check that a written video's audio starts and ends where the original's did depend on the sound actually present, not on lengths that containers declare inexactly.

## Requirements

### Requirement: Sync check measures the decoded audio
The system SHALL verify the end of each written audio stream against the length of the audio decoded from that stream, and SHALL NOT fail a file because the container declares a rounded or padded length that differs from the decoded one.

#### Scenario: Container with a rounded declared length
- **WHEN** a written MKV declares an audio length 23 ms longer than its decoded audio and the decoded audio ends within one audio frame of the original
- **THEN** the file passes the sync check

#### Scenario: Real drift is still caught
- **WHEN** a written audio stream decodes to a length that differs from the original's by more than one audio frame
- **THEN** the file fails with the measured difference

#### Scenario: Audio that starts late on the timeline
- **WHEN** the written audio starts 0.5 s after the container start
- **THEN** the measured length excludes that start offset and the file passes if its end matches the original's
