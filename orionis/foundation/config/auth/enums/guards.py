# ruff: noqa: S105
# Keep the existing boundary behavior and deliberately shaped fixtures.
"""Enumerate the authentication guards shipped with the framework."""

from enum import StrEnum


class Guards(StrEnum):
    """
    Enumerate the authentication guards shipped with the framework.

    Attributes
    ----------
    SESSION : str
        Guard resolving the identity from the HTTP session.
    TOKEN : str
        Guard resolving the identity from a personal access token.
    JWT : str
        Guard validating a signed, short-lived JWT access credential.
    """

    SESSION = "session"
    TOKEN = "token"
    JWT = "jwt"
