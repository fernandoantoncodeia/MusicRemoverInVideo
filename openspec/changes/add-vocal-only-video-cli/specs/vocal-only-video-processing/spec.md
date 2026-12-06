# Spec Delta

## Purpose

Defines how the tool turns one video file into a new video whose audio contains only the vocals of the original, kept in exact sync with the unchanged video, from a simple command line on Windows and macOS.

## ADDED Requirements

### Requirement: Vocals-only output video
The system SHALL, for an input video, produce a new video file whose audio consists only of the separated vocal stem of each processed audio stream, and whose video stream is copied without re-encoding.

#### Scenario: Single video processed
- **WHEN** the user runs the tool with the path of a video that has one audio stream
- **THEN** a new video is written with the original video stream bit-identical and one audio stream containing only vocals

#### Scenario: Multiple audio streams
- **WHEN** the input has several audio streams (for example two languages)
- **THEN** every audio stream is separated and replaced by its vocals-only version, preserving stream order, language and title tags

#### Scenario: No audio stream
- **WHEN** the input has no audio stream
- **THEN** the file is skipped with a clear message and no output is written

### Requirement: Audio and video stay synchronized
The system SHALL keep the vocals-only audio aligned with the video: each audio stream SHALL start and end at the same position on the video's timeline as the original (within one audio frame, the encoder's own padding), so no drift is introduced at any point of the file.

#### Scenario: Long video without drift
- **WHEN** a video of two hours is processed
- **THEN** the output audio ends within one audio frame of where the original audio ended, and a vocal event at any timestamp falls at the same timestamp as in the original

#### Scenario: Audio stream with a start offset
- **WHEN** the original audio stream starts later or earlier than the video stream
- **THEN** the output audio stream starts at the same offset

#### Scenario: Very long input
- **WHEN** the input audio is long enough that separating it in one piece would exhaust memory
- **THEN** it is processed in consecutive segments that are rejoined without gaps, overlaps or cumulative offset

### Requirement: Output naming and non-destructive behavior
The system SHALL never modify or delete the original file. When `--output-file` is given (single input only) it SHALL write exactly there; otherwise it SHALL name the output `<name>-vocals<ext>`, placed beside the input or, when `--output-dir` is given, in that directory keeping the input's relative subfolder path.

#### Scenario: Default output location
- **WHEN** `lesson01.mp4` is processed without `--output-dir` or `--output-file`
- **THEN** `lesson01-vocals.mp4` is created in the same folder and `lesson01.mp4` is unchanged

#### Scenario: Output file parameter
- **WHEN** a single file is processed with `--output-file out/clean.mp4`
- **THEN** the result is written to `out/clean.mp4`

#### Scenario: Output file with a batch
- **WHEN** `--output-file` is combined with a folder input
- **THEN** the tool exits non-zero before processing, explaining that `--output-file` needs a single file

#### Scenario: Output directory
- **WHEN** `--output-dir D:\clean` is given with a recursive folder input
- **THEN** each result is written under `D:\clean` as `<name>-vocals<ext>` with its relative subfolder

#### Scenario: Output would overwrite the original
- **WHEN** the resolved output path is the same file as the input (possible only with `--output-file`)
- **THEN** that file is refused with an error and the original is left intact

#### Scenario: Existing output
- **WHEN** the output file already exists and `--overwrite` is not given
- **THEN** the file is skipped with a message and left intact

#### Scenario: Interrupted run
- **WHEN** processing is interrupted or fails midway
- **THEN** no partial output file is left at the final path and temporary files are removed

### Requirement: Cross-platform operation and dependency checks
The system SHALL run on Windows and macOS with the same command line, handle paths with spaces and non-ASCII characters, and verify before processing that ffmpeg, ffprobe and the separation engine are available, reporting what is missing and how to install it.

#### Scenario: ffmpeg missing
- **WHEN** ffmpeg cannot be found on PATH or via its override variable
- **THEN** the tool exits non-zero before touching any file and names the missing dependency

#### Scenario: Accelerator selection
- **WHEN** a CUDA GPU or Apple MPS is available and `--device` is not given
- **THEN** it is used for separation, otherwise the CPU is used

#### Scenario: GPU present but unusable
- **WHEN** an NVIDIA GPU is present but the separation engine can only use the CPU
- **THEN** the tool announces the device in use and explains that the GPU is not usable and where to find the fix

### Requirement: Self-documenting command line
The system SHALL describe itself: `--help` SHALL explain what the tool does and document every option with its default and effect, with usage examples, the exit statuses and the environment variables it reads; installation, usage and testing SHALL also be documented in README, INSTALL, USAGE and TESTING documents.

#### Scenario: Help lists every option
- **WHEN** the user runs `vocals-only --help`
- **THEN** every option appears with an explanation, followed by examples, exit statuses and environment variables

### Requirement: Progress and exit status
The system SHALL report progress per file and stage, and SHALL exit with status 0 only when every selected file was processed or deliberately skipped.

#### Scenario: Successful run
- **WHEN** all selected files are processed
- **THEN** the tool prints a summary of processed and skipped counts and exits 0

#### Scenario: Processing failure
- **WHEN** a file cannot be decoded or separated
- **THEN** the error is reported with the file name and the exit status is non-zero
