"""Recorder-specific exceptions."""

from __future__ import annotations


class RecorderError(Exception):
    """Base class for recorder failures."""


class ConfigurationError(RecorderError, ValueError):
    """Configuration or environment resolution failed."""


class ValidationError(RecorderError, ValueError):
    """Input failed validation."""


class AuthorityError(RecorderError, PermissionError):
    """The actor is not permitted to perform the operation."""


class NotFoundError(RecorderError, LookupError):
    """A referenced record does not exist."""


class ConflictError(RecorderError):
    """The requested change conflicts with the current record state."""


class IntegrityError(RecorderError):
    """Database or artifact integrity verification failed."""
