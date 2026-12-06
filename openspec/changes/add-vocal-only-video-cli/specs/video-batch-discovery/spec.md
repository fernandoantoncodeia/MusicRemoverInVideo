# Spec Delta

## Purpose

Defines how the tool decides which video files to process from a file, a folder, or a folder tree, and how it reports results across a batch.

## ADDED Requirements

### Requirement: Single file, folder, and recursive input
The system SHALL accept one path argument that is a file, or a folder whose video files are all processed, or a folder processed together with every subfolder when `--recursive` is given.

#### Scenario: File argument
- **WHEN** the path is a video file
- **THEN** only that file is processed

#### Scenario: Folder argument
- **WHEN** the path is a folder and `--recursive` is not given
- **THEN** video files directly in that folder are processed and subfolders are ignored

#### Scenario: Recursive folder argument
- **WHEN** the path is a folder and `--recursive` is given
- **THEN** video files in the folder and all nested subfolders are processed

#### Scenario: Path does not exist
- **WHEN** the path does not exist
- **THEN** the tool exits non-zero with a clear message and processes nothing

### Requirement: Video file recognition
The system SHALL recognize videos by container extension (at least mp4, mkv, mov, avi, webm, m4v, wmv, flv, ts), case-insensitively, and SHALL ignore its own previously generated outputs so repeated runs do not process them again.

#### Scenario: Mixed folder
- **WHEN** a folder contains videos, documents and images
- **THEN** only the video files are selected

#### Scenario: Re-run on a processed folder
- **WHEN** the folder already contains `*-vocals.*` outputs from an earlier run
- **THEN** those outputs are not selected as inputs, and inputs whose output exists are skipped

### Requirement: Dry run and batch resilience
The system SHALL offer `--dry-run` listing the files and output paths it would produce without writing anything, and during a batch SHALL continue after a failing file and report all failures at the end.

#### Scenario: Dry run
- **WHEN** `--dry-run` is given
- **THEN** the planned inputs and outputs are listed and no file or temporary data is written

#### Scenario: One bad file in a batch
- **WHEN** one of ten files is corrupt
- **THEN** the other nine are processed and the final summary lists the failed file with its error
