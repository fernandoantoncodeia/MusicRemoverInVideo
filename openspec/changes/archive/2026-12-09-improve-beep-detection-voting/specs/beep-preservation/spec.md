# Spec Delta

## Purpose

Timer beeps are recognised by agreement of several independent mechanisms, so human-timed timers are kept.

## MODIFIED Requirements

### Requirement: Criteria for the assessment verdict
The system SHALL treat a pitch as eligible when it recurs 3 or more times (within 3 %) and at least 70 % of its tones are loud and 150 ms or longer. It SHALL classify a stream as a clear pattern when an eligible pitch has a strict time grid, or has 4 or more votes, 12 or more tones and a pitch of 750 Hz or more; as weak signs for any other eligible pitch; otherwise as none.

#### Scenario: Timer dropped by hand
- **WHEN** a video has the same steady tone, at one level, about 100 times through a workout, at irregular times (after each exercise)
- **THEN** the stream is classified as a clear pattern

#### Scenario: Loud tones that drift
- **WHEN** a pitch has loud, long tones whose pitch wanders by tens of Hz and whose level jumps
- **THEN** it is classified as weak signs, not clear

#### Scenario: Low pitch without a grid
- **WHEN** an eligible pitch below 750 Hz has 4 or more votes and 12 or more tones but no strict grid
- **THEN** it is classified as weak signs

#### Scenario: Few tones without a grid
- **WHEN** an eligible pitch has fewer than 12 tones and no strict grid
- **THEN** it is classified as weak signs even if 4 votes agree

#### Scenario: Timer with a few extra chimes
- **WHEN** a timer's beeps are on a 20 s grid but the same pitch also sounds at some other times
- **THEN** the stream is still classified as a clear pattern if the on-grid tones are at least 40 % of the pitch's tones

#### Scenario: Short or quiet tones
- **WHEN** a pitch recurs many times but its tones are mostly short or quiet, as music and voice produce
- **THEN** it is not eligible and the stream is classified as none

## ADDED Requirements

### Requirement: Attention limit on a clear pattern
The system SHALL NOT classify a pitch as a clear pattern when its beeps are more numerous than a person can attend to: beeps less than 3 s apart form one group, and a pitch with more than 1.6 groups per 30 s of audio (never fewer than 12 groups allowed), or a median group of more than 8 beeps, SHALL be at most weak signs.

#### Scenario: Steady tone far too often
- **WHEN** a steady tone of one pitch sounds every 4 s for 5 minutes
- **THEN** the stream is classified as weak signs, not clear

#### Scenario: Countdown groups
- **WHEN** a timer sounds 3-5 beeps before each set about every 30 s
- **THEN** each countdown counts as one group and the stream is still classified as clear

### Requirement: Votes on an eligible pitch
The system SHALL put each eligible pitch to a vote of five independent mechanisms: pure (loud, long tones are 70 % or more), tonal (80 % or more of the tones within 3 Hz of the pitch), steady (robust level spread of 0.25 or less), spread (tones in 3 or more of 10 equal slices of the audio) and rhythm (a strict time grid, or half of the gaps between beeps within 10 % of one interval or of 2-3 times it). Rhythm is one vote and never required.

#### Scenario: Timer tone against voice at the same pitch
- **WHEN** one pitch holds a synthesised tone and another holds voice or music at a similar pitch
- **THEN** the tone passes tonal and steady, and the voice or music does not

### Requirement: Re-assessing a past run
The system SHALL provide `scripts/reassess_log.py`, which reads a log of a past run, re-assesses the source of every file reported as "possible timer beeps ... not kept" without separating or writing any video, and lists the files whose beeps would now be kept.

#### Scenario: Log with not-kept files
- **WHEN** the script runs on a log with files reported as not kept
- **THEN** it writes a report with the old and new verdict per audio stream and a list of the sources now classified as clear
