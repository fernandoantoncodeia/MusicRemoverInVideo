# batch-resilience Specification

## Purpose

A long batch must finish whatever the files are called or contain.

## Requirements

### Requirement: Output never fails on file names
The system SHALL print file names containing characters the console encoding cannot represent without raising, writing such characters as escapes.

#### Scenario: Emoji in a name on a cp1252 console
- **WHEN** a file named `40_Fire Up 🔥 Your Abs.mp4` is processed and stdout is a cp1252 stream
- **THEN** its progress line is printed with the emoji as `\U0001f525` and the batch continues

### Requirement: One file never stops the batch
The system SHALL record any error in one file, expected or not, as that file's failure and SHALL continue with the remaining files, listing every failure in the final summary.

#### Scenario: Unexpected exception
- **WHEN** processing one file raises an unexpected exception
- **THEN** that file is reported as failed, the others are processed, and the exit status is 1

### Requirement: Discovery tolerates unreadable entries
The system SHALL skip folders or entries it cannot read while listing videos, and list the rest.

#### Scenario: Unreadable entry
- **WHEN** a folder or entry cannot be read during the scan
- **THEN** it is skipped and the other videos are still found
