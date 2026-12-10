# beep-preservation Specification

## Purpose

Keeps the timer beeps of a video (the cues that mark the start and end of sets) in the vocals-only result without bringing the music back: found automatically, warned about when uncertain, and forceable either way.

## Requirements

### Requirement: Beep assessment before separation
The system SHALL, unless `--no-keep-beeps` is given, assess the original audio of each audio stream before separating it and classify it as a clear beep pattern, weak signs, or none.

#### Scenario: Timer over music
- **WHEN** a video's audio has a beep of the same pitch every 20 s over music
- **THEN** the stream is classified as a clear beep pattern

#### Scenario: A few similar tones
- **WHEN** a stream has loud, long tones of one pitch that repeat but do not follow a regular timing
- **THEN** it is classified as weak signs

#### Scenario: No tones
- **WHEN** a stream has no recurring pure tone, or only short or quiet tones such as music and voice produce
- **THEN** it is classified as none, nothing is reported about beeps and its result is identical to a run without beep support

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

### Requirement: Automatic beep keeping on a clear pattern
The system SHALL, when a stream is classified as a clear beep pattern and neither flag is given, restore its beeps into the vocals-only audio, and SHALL say in the progress output that it did so and how to turn it off.

#### Scenario: Beeps over music
- **WHEN** a video whose music is overlaid by recurring pure-tone beeps is processed with no beep option
- **THEN** every beep is audible in the result at the same position on the timeline as in the original, and the music around the beeps is not

#### Scenario: Video with only music and beeps
- **WHEN** a video without any voice, only music and beeps, is processed with no beep option
- **THEN** the result is silent except for the beeps

### Requirement: Warning on weak signs
The system SHALL NOT restore beeps for a stream classified as weak signs, and SHALL list at the end of the run every file that had weak signs, with the pitch and count found and the option that forces keeping them. The warning SHALL NOT change the exit status.

#### Scenario: Weak signs in one file of a batch
- **WHEN** a batch is processed and one file has weak signs
- **THEN** that file's result has no restored beeps and the closing summary names the file and says `--keep-beeps` would restore them

#### Scenario: Warning does not fail the run
- **WHEN** every file succeeded and some had weak signs
- **THEN** the exit status is 0

### Requirement: Forcing beep keeping on or off
The system SHALL offer `--keep-beeps`, which restores the beeps of every stream whatever the assessment says, and `--no-keep-beeps`, which runs no analysis and restores nothing. Giving both SHALL be a usage error with exit status 2.

#### Scenario: Forced on with weak signs
- **WHEN** a stream with weak signs is processed with `--keep-beeps`
- **THEN** the beeps found are restored and no weak-signs warning is shown for it

#### Scenario: Forced off with a clear pattern
- **WHEN** a stream with a clear pattern is processed with `--no-keep-beeps`
- **THEN** its result is the plain vocals-only audio, no analysis is run and no warning is shown

#### Scenario: Both flags
- **WHEN** both flags are given
- **THEN** nothing is processed and the exit status is 2

### Requirement: What counts as a beep
The system SHALL treat as a beep a sound in the original audio that is loud, almost a single pure tone, between about 100 ms and 3 s long, whose pitch recurs at least three times in the same audio stream, and that the voice separation removed (confirmed after separation, whichever way beep keeping was turned on). It SHALL NOT restore voices, music notes, or any sound that the separation already kept.

#### Scenario: Voice at a similar pitch
- **WHEN** a person speaks or sings at the pitch of the beeps
- **THEN** that speech is not treated as a beep and is not duplicated in the result

#### Scenario: Isolated tone
- **WHEN** a tone occurs only once or twice in a stream
- **THEN** it is not restored

#### Scenario: Beep interrupted by loud sound
- **WHEN** a beep is briefly masked by other sound and comes back at the same pitch within 60 ms
- **THEN** the two parts are treated as one beep

### Requirement: Beeps are isolated from the music
The system SHALL take from the original only the narrow band around the pitch of each beep, only for the duration of that beep plus a short fade at each end, so that a restored beep brings back no audible music and starts and ends without a click.

#### Scenario: Music under a beep
- **WHEN** music plays during a beep
- **THEN** the sound added to the result is the beep's band only, at least 20 dB below the music's level outside that band

#### Scenario: No clicks
- **WHEN** a beep is restored
- **THEN** its edges are faded, never cut

### Requirement: Beep restoration keeps sync and length
The system SHALL leave the length, sample rate, channel layout and position on the timeline of every audio stream exactly as the vocals-only processing defines them; restoring beeps SHALL NOT move any sound.

#### Scenario: Sync check still applies
- **WHEN** a video is processed with `--keep-beeps`
- **THEN** each audio stream still starts and ends within one audio frame of the original and the result is verified the same way as without the option

#### Scenario: Several audio streams
- **WHEN** the video has several audio streams
- **THEN** beeps are detected and restored per stream, from that stream's own original

### Requirement: Beep report and dependency check
The system SHALL report, for each audio stream whose beeps are restored, how many were restored and at which pitch, and SHALL say so when a forced run finds none. If `--keep-beeps` is given and a needed component is not installed, the system SHALL name it and how to install it before any file is touched and exit with status 2. If the component is missing without either flag, the system SHALL skip the assessment, warn once, and process the files as without beep support.

#### Scenario: Beeps found
- **WHEN** beeps are restored for a stream
- **THEN** the progress output states the count and the pitch (for example "kept 38 beeps at 991 Hz")

#### Scenario: Forced on, none found
- **WHEN** `--keep-beeps` is given and no beep is found in a stream
- **THEN** the progress output says none were found and the result is the same as without beeps

#### Scenario: Forced on, missing component
- **WHEN** `--keep-beeps` is given and the numeric library is not installed
- **THEN** nothing is processed, the missing library is named with its install command, and the exit status is 2

#### Scenario: Automatic mode, missing component
- **WHEN** no beep option is given and the numeric library is not installed
- **THEN** one warning says beep detection was skipped and why, and every file is processed as without beep support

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
