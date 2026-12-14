"""Domain-level exceptions."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for errors raised by the domain layer."""


class ValidationError(DomainError):
    """Raised when a part specification breaks one or more design rules."""

    def __init__(self, issues: list[str]):
        self.issues = issues
        super().__init__("; ".join(issues))


class NotFoundError(DomainError):
    """Raised when a requested entity does not exist."""
