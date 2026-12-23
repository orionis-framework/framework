"""Expose issued JWT credentials and their public expiration metadata."""

from typing import Final


class JwtTokenPair:
    """
    Hold a signed access token and its single-use refresh secret.

    The HTTP JSON encoder rejects this object, including in nested responses.
    Read the token attributes explicitly when constructing an authorized response.
    """

    __slots__ = (
        "access_token",
        "expires_at",
        "refresh_expires_at",
        "refresh_token",
        "scope",
    )
    """Keep issued credentials and deadlines in fixed, read-only attributes."""

    access_token: Final[str]
    """Carry the signed access credential for explicit delivery."""
    refresh_token: Final[str]
    """Carry the single-use refresh secret for explicit delivery."""
    expires_at: Final[int]
    """Record the access expiration as Unix seconds before clock leeway."""
    refresh_expires_at: Final[int]
    """Record the earlier absolute or idle deadline for this refresh secret."""
    scope: Final[str]
    """List the granted abilities as space-delimited scope names."""

    def __init__(
        self,
        *,
        access_token: str,
        refresh_token: str,
        expires_at: int,
        refresh_expires_at: int,
        scope: str,
    ) -> None:
        """Capture a committed access and refresh grant.

        Parameters
        ----------
        access_token : str
            Signed access credential for the authorization header.
        refresh_token : str
            Opaque secret for the current generation of the refresh family.
        expires_at : int
            Access expiration in Unix seconds, before clock skew.
        refresh_expires_at : int
            Earliest absolute or inactivity deadline for the current refresh.
        scope : str
            Space-delimited, explicitly selected credential abilities.

        Returns
        -------
        None
            Initialize the credentials and public grant metadata.
        """
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.expires_at = expires_at
        self.refresh_expires_at = refresh_expires_at
        self.scope = scope

    def __setattr__(self, name: str, value: object) -> None:
        """Initialize each attribute once.

        Parameters
        ----------
        name : str
            Attribute being initialized.
        value : object
            Initial value of the attribute.

        Returns
        -------
        None
            Store the value on the newly constructed pair.

        Raises
        ------
        AttributeError
            If a caller attempts to replace an existing credential or deadline.
        """
        if hasattr(self, name):
            message = f"{type(self).__name__} attributes are read-only."
            raise AttributeError(message)
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        """Prevent removal of an issued grant attribute.

        Parameters
        ----------
        name : str
            Attribute requested for deletion.

        Returns
        -------
        None
            Deletion always raises an exception.

        Raises
        ------
        AttributeError
            Whenever deletion is attempted.
        """
        message = f"Cannot delete {name!r} from {type(self).__name__}."
        raise AttributeError(message)

    def __repr__(self) -> str:
        """Represent the grant using only its public deadlines and scope.

        Returns
        -------
        str
            Redacted representation suitable for diagnostics.
        """
        return (
            f"{type(self).__name__}(expires_at={self.expires_at!r}, "
            f"refresh_expires_at={self.refresh_expires_at!r}, scope={self.scope!r})"
        )

    def toDict(self) -> dict[str, object]:
        """Return metadata without either bearer secret.

        Returns
        -------
        dict[str, object]
            Credential type, deadlines and scope without plaintext tokens.
        """
        return {
            "token_type": "Bearer",
            "expires_at": self.expires_at,
            "refresh_expires_at": self.refresh_expires_at,
            "scope": self.scope,
        }
