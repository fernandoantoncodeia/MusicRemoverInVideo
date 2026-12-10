# Spec Delta

## Purpose

Interval (Tabata) timers and lower-pitched timers are kept.

## MODIFIED Requirements

### Requirement: Attention limit on a clear pattern
The system SHALL NOT classify a pitch as a clear pattern when its beeps are more numerous than a person can attend to: beeps less than 3 s apart form one group, and a pitch with more than 4 groups per 30 s of audio (never fewer than 12 groups allowed), or a median group of more than 8 beeps, SHALL be at most weak signs.

#### Scenario: Steady tone far too often
- **WHEN** a steady tone of one pitch sounds every 4 s for 5 minutes
- **THEN** the stream is classified as weak signs, not clear

#### Scenario: Countdown groups
- **WHEN** a timer sounds 3-5 beeps before each set about every 30 s
- **THEN** each countdown counts as one group and the stream is still classified as clear

#### Scenario: Tabata timer
- **WHEN** a 30-minute interval workout has a steady 1000 Hz beep every 10 s
- **THEN** the stream is classified as clear

### Requirement: Criteria for the assessment verdict
The system SHALL treat a pitch as eligible when it recurs 3 or more times (within 3 %) and at least 70 % of its tones are loud and 150 ms or longer. It SHALL classify a stream as a clear pattern when an eligible pitch has a strict time grid, or has 4 or more votes, 12 or more tones and a pitch of 550 Hz or more; as weak signs for any other eligible pitch; otherwise as none.

#### Scenario: Timer dropped by hand
- **WHEN** a video has the same steady tone, at one level, about 100 times through a workout, at irregular times (after each exercise)
- **THEN** the stream is classified as a clear pattern

#### Scenario: Loud tones that drift
- **WHEN** a pitch has loud, long tones whose pitch wanders by tens of Hz and whose level jumps
- **THEN** it is classified as weak signs, not clear

#### Scenario: Low pitch without a grid
- **WHEN** an eligible pitch below 550 Hz has 4 or more votes and 12 or more tones but no strict grid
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
