"""Expose authentication contracts, guards, credentials and exceptions."""

from typing import TYPE_CHECKING as _TYPE_CHECKING
from orionis._exports import resolve_export as _resolve_export

if _TYPE_CHECKING:
    from orionis.auth.authorization.policy import Policy
    from orionis.auth.authorization.snapshot import AuthorizationSnapshot
    from orionis.auth.concerns.authenticatable import Authenticatable
    from orionis.auth.concerns.authorizable import Authorizable
    from orionis.auth.context.context import AuthenticationContext
    from orionis.auth.entities.access_token import AccessToken
    from orionis.auth.entities.new_access_token import NewAccessToken
    from orionis.auth.entities.jwt_token_pair import JwtTokenPair
    from orionis.auth.concerns.must_verify_email import MustVerifyEmail
    from orionis.auth.exceptions import (
        AuthConfigurationException,
        AuthenticationException,
        AuthException,
        AuthorizationException,
        GuardNotFoundException,
        IdentityProviderException,
        PolicyNotFoundException,
        TokenException,
        JwtAuthenticationException,
        JwtRequestException,
        JwtRefreshException,
        JwtStorageException,
    )

__all__ = [
    "AccessToken",
    "AuthConfigurationException",
    "AuthException",
    "Authenticatable",
    "AuthenticationContext",
    "AuthenticationException",
    "Authorizable",
    "AuthorizationException",
    "AuthorizationSnapshot",
    "GuardNotFoundException",
    "IdentityProviderException",
    "JwtAuthenticationException",
    "JwtRefreshException",
    "JwtRequestException",
    "JwtStorageException",
    "JwtTokenPair",
    "MustVerifyEmail",
    "NewAccessToken",
    "Policy",
    "PolicyNotFoundException",
    "TokenException",
]
"""List the public authentication package exports."""

_EXCEPTIONS_MODULE = "orionis.auth.exceptions"
"""Locate the shared module defining authentication failures."""

_EXPORTS = {
    "JwtTokenPair": ("orionis.auth.entities.jwt_token_pair", "JwtTokenPair"),
    "JwtAuthenticationException": (_EXCEPTIONS_MODULE, "JwtAuthenticationException"),
    "JwtRequestException": (_EXCEPTIONS_MODULE, "JwtRequestException"),
    "JwtRefreshException": (_EXCEPTIONS_MODULE, "JwtRefreshException"),
    "JwtStorageException": (_EXCEPTIONS_MODULE, "JwtStorageException"),
    "AccessToken": ("orionis.auth.entities.access_token", "AccessToken"),
    "AuthConfigurationException": (_EXCEPTIONS_MODULE, "AuthConfigurationException"),
    "AuthException": (_EXCEPTIONS_MODULE, "AuthException"),
    "Authenticatable": ("orionis.auth.concerns.authenticatable", "Authenticatable"),
    "AuthenticationContext": ("orionis.auth.context.context", "AuthenticationContext"),
    "AuthenticationException": (_EXCEPTIONS_MODULE, "AuthenticationException"),
    "Authorizable": ("orionis.auth.concerns.authorizable", "Authorizable"),
    "AuthorizationException": (_EXCEPTIONS_MODULE, "AuthorizationException"),
    "AuthorizationSnapshot": (
        "orionis.auth.authorization.snapshot",
        "AuthorizationSnapshot",
    ),
    "GuardNotFoundException": (_EXCEPTIONS_MODULE, "GuardNotFoundException"),
    "IdentityProviderException": (_EXCEPTIONS_MODULE, "IdentityProviderException"),
    "MustVerifyEmail": ("orionis.auth.concerns.must_verify_email", "MustVerifyEmail"),
    "NewAccessToken": ("orionis.auth.entities.new_access_token", "NewAccessToken"),
    "Policy": ("orionis.auth.authorization.policy", "Policy"),
    "PolicyNotFoundException": (_EXCEPTIONS_MODULE, "PolicyNotFoundException"),
    "TokenException": (_EXCEPTIONS_MODULE, "TokenException"),
}
"""Map public names to their defining modules and attributes."""


def __getattr__(name: str) -> object:
    """
    Resolve and cache a public package export.

    Parameters
    ----------
    name : str
        Public attribute requested from this package.

    Returns
    -------
    object
        Exported object from its defining module.

    Raises
    ------
    AttributeError
        If the requested attribute is not exported.
    """
    return _resolve_export(globals(), _EXPORTS, name)


def __dir__() -> list[str]:
    """
    List loaded attributes and declared public exports.

    Returns
    -------
    list[str]
        Sorted attribute names available on this package.
    """
    return sorted(globals().keys() | _EXPORTS.keys())
