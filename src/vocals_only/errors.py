"""Exception types shared across the package."""

from __future__ import annotations


class VocalsOnlyError(Exception):
    """A failure with a message that is safe to show to the user as is."""


class DependencyError(VocalsOnlyError):
    """A required external tool is missing or unusable."""


class UsageError(VocalsOnlyError):
    """The command line asks for something that cannot be done."""


class ProcessingError(VocalsOnlyError):
    """One file could not be processed."""


class OutputConflict(ProcessingError):
    """The output path would overwrite the original file."""
