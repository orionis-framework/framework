"""Normalize authentication and authorization keys for identity lookups."""

from typing import TYPE_CHECKING
from uuid import UUID
from orionis.auth.exceptions import AuthException

if TYPE_CHECKING:
    from orionis.auth.contracts.authenticatable import IAuthenticatable

# Attribute used when the object does not expose ORM metadata.
_FALLBACK_PRIMARY_KEY: str = "id"
"""Attribute used when the object does not expose ORM metadata."""
_MAX_KEY_LENGTH: int = 255
"""Max key length value used by ``functions``."""


def _scalar_key(identifier: object, message: str) -> str:
    """
    Normalize a persisted integer, string or UUID to bounded text.

    Parameters
    ----------
    identifier : object
        Key returned by the application's identity.
    message : str
        Error identifying the contract that supplied an invalid key.

    Returns
    -------
    str
        Canonical text used for credential lookup or authorization.

    Raises
    ------
    orionis.auth.AuthException
        If the key is empty, unsupported or exceeds the identifier length limit.
    """
    if (
        not isinstance(identifier, (int, str, UUID))
        or isinstance(identifier, bool)
        or (
            isinstance(identifier, int)
            and identifier.bit_length() > 4 * _MAX_KEY_LENGTH
        )
    ):
        raise AuthException(message)
    key = str(identifier)
    if not key or len(key) > _MAX_KEY_LENGTH:
        raise AuthException(message)
    return key


def authentication_identifier(identity: IAuthenticatable) -> str:
    """
    Normalize the provider lookup key for a JWT subject.

    Parameters
    ----------
    identity : orionis.auth.contracts.IAuthenticatable
        Identity exposing the persisted authentication identifier.

    Returns
    -------
    str
        Canonical subject used to reload and verify the exact identity.

    Raises
    ------
    orionis.auth.AuthException
        If the identity cannot supply a supported persisted authentication key.
    """
    identify = getattr(identity, "getAuthIdentifier", None)
    message = "JWT authentication requires a persisted identity with a scalar key."
    if not callable(identify):
        raise AuthException(message)
    return _scalar_key(identify(), message)


def authorizable_key(identity: object) -> tuple[str, str]:
    """
    Normalize a persisted identity's polymorphic authorization key.

    Parameters
    ----------
    identity : object
        Identity exposing getAuthorizableType and getAuthorizableId.

    Returns
    -------
    tuple[str, str]
        Stable owner type and canonical textual identifier.

    Raises
    ------
    orionis.auth.AuthException
        If the identity has no valid persisted scalar key.
    """
    describe = getattr(identity, "getAuthorizableType", None)
    identify = getattr(identity, "getAuthorizableId", None)
    error_msg = "Authorization requires a persisted identity with a scalar key."
    if not callable(describe) or not callable(identify):
        raise AuthException(error_msg)
    kind = describe()
    identifier = identify()
    if not isinstance(kind, str) or not kind or len(kind) > _MAX_KEY_LENGTH:
        raise AuthException(error_msg)
    return kind, _scalar_key(identifier, error_msg)


def model_primary_key(instance: object) -> str:
    """
    Return the primary key attribute of a model instance.

    The lookup is duck typed on purpose: the authentication module must
    never import the ORM model class, so it only reads the metadata the
    ORM metaclass already publishes.

    Parameters
    ----------
    instance : object
        Object expected to expose ``__meta__.primary_key``.

    Returns
    -------
    str
        Name of the primary key attribute, falling back to ``"id"`` for
        objects without ORM metadata.
    """
    meta = getattr(type(instance), "__meta__", None)
    primary_key = getattr(meta, "primary_key", None)
    if isinstance(primary_key, str) and primary_key:
        return primary_key
    return _FALLBACK_PRIMARY_KEY
