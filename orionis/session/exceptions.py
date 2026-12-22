"""Provide session operations.

Includes ``SessionException``, ``SessionStorageException``.
"""

from __future__ import annotations


class SessionException(Exception):
    """Base class for all session-related exceptions."""


class SessionStorageException(SessionException):
    """Raised when a backing-store operation fails unexpectedly."""


class SessionCommitFailure(SessionException):
    """Signal a guarded web write rejected before any headers are sent."""

    def __init__(self, *, revoked: bool) -> None:
        """Describe whether the prior session was revoked or edited.

        Parameters
        ----------
        revoked : bool
            Whether the previous identifier no longer exists.

        Returns
        -------
        None
            Initialize the failure with its public HTTP status.
        """
        self.status = 401 if revoked else 409
        """HTTP status for a revoked identifier or conflicting write."""
        super().__init__("Session no longer valid." if revoked else "Session changed.")
