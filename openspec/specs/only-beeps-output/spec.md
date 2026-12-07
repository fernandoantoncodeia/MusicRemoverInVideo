# only-beeps-output Specification

## Purpose

Lets the user turn a video into one whose only sound is its timer beeps, to play their own music over it and still hear when sets start and end.

## Requirements

### Requirement: Beeps-only output
The system SHALL offer the option `--only-beeps`. With it, each processed video SHALL be written with its picture copied unchanged and each audio stream containing only the timer beeps of the corresponding original stream, silence elsewhere, no voice and no music, at the same positions on the timeline as in the original.

#### Scenario: Timer over music and voice
- **WHEN** a video with voice, music and a recurring beep is processed with `--only-beeps`
- **THEN** the result is silent except for the beeps, each at the position it had in the original

#### Scenario: Several audio streams
- **WHEN** the video has several audio streams
- **THEN** each stream is reduced to its own beeps

#### Scenario: Length and sync
- **WHEN** a video is processed with `--only-beeps`
- **THEN** each audio stream keeps the original's start, end, sample rate and channel layout, and passes the same sync verification as a vocals-only result

### Requirement: Beeps-only needs no separation engine
The system SHALL NOT start the separation engine or require it to be installed in this mode, and SHALL still check ffmpeg and the numeric library before any file is touched.

#### Scenario: No Demucs installed
- **WHEN** `--only-beeps` is given and Demucs is not installed
- **THEN** the files are processed normally

#### Scenario: Missing numeric library
- **WHEN** `--only-beeps` is given and numpy is not installed
- **THEN** nothing is processed, numpy is named with its install command, and the exit status is 2

### Requirement: Which beeps are kept in beeps-only mode
The system SHALL keep, in this mode, the pitch of a clear timer when the stream has one and no other pitch; when the stream has no clear timer it SHALL keep every beep-like pitch found. It SHALL report how many beeps were kept and at which pitch.

#### Scenario: Weak signs
- **WHEN** a stream has weak signs of beeps and is processed with `--only-beeps`
- **THEN** those beeps are kept and no weak-signs warning is shown for it

#### Scenario: Clear timer and stray tones
- **WHEN** a stream has a clear timer and also other recurring tones that come from voice or music
- **THEN** only the timer's beeps are kept and the rest of the result is silent

#### Scenario: Stream without beeps in a video that has beeps elsewhere
- **WHEN** one audio stream has beeps and another has none
- **THEN** the first keeps its beeps and the second becomes silent

### Requirement: Videos without beeps are skipped in beeps-only mode
The system SHALL skip, with a message and without writing a result, a video in which no stream has any beep, and SHALL count it as skipped, not failed.

#### Scenario: Nothing to keep
- **WHEN** `--only-beeps` is given for a video without any beep
- **THEN** the file is skipped with "no timer beeps found", no result is written and the exit status stays 0

### Requirement: Naming and option conflicts in beeps-only mode
The system SHALL name results `<name>-beeps<ext>` in this mode, SHALL NOT select its own `-beeps` results as inputs, and SHALL treat `--only-beeps` together with `--keep-beeps` or `--no-keep-beeps` as a usage error with exit status 2.

#### Scenario: Result name
- **WHEN** `lesson.mp4` is processed with `--only-beeps`
- **THEN** the result is `lesson-beeps.mp4` beside it, or in the output directory when one is given

#### Scenario: Repeating the command
- **WHEN** the command is run again on the same folder
- **THEN** `-beeps` results are not selected as inputs

#### Scenario: Conflicting options
- **WHEN** `--only-beeps` and `--keep-beeps` are both given
- **THEN** nothing is processed and the exit status is 2
