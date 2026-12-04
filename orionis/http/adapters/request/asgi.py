# ruff: noqa: ANN401
# Keep the existing boundary behavior and deliberately shaped fixtures.
"""Adapt an ASGI scope dictionary to the transport adapter contract."""

from __future__ import annotations
from typing import TYPE_CHECKING
from orionis.http.adapters.request._headers import RequestHeadersAdapter
from orionis.http.payload.estructures.headers import Headers

if TYPE_CHECKING:
    from typing import Any

# Sentinel that marks per-request lazy fields as "not yet resolved"
_MISSING: Any = object()
"""Sentinel that marks per-request lazy fields as "not yet resolved"."""


class ASGITransportAdapter(RequestHeadersAdapter):
    """
    Adapt an ASGI scope dictionary to the transport adapter contract.

    Returns
    -------
    None
        This class exposes request data accessors and state overrides.
    """

    # Store scope data, request state, and resolved fields.
    __slots__ = (
        "__client",
        "__overrides",
        "__scope",
    )
    """Store scope data, request state, and resolved fields."""

    def __init__(self, scope: dict) -> None:
        """
        Initialize the adapter with an ASGI scope dictionary.

        Parameters
        ----------
        scope : dict
            Provide the ASGI scope mapping.

        Returns
        -------
        None
            Return ``None``.
        """
        # Store the request scope.
        self.__scope: dict = scope
        """Provide the ASGI scope mapping."""
        # Keep all overrides and computed fields in one dictionary.
        self.__overrides: dict[str, Any] = {}
        """Keep all overrides and computed fields in one dictionary."""
        # Mark fields to be resolved on their first access.
        self.__client: Any = _MISSING
        """Mark fields to be resolved on their first access."""
        super().__init__(Headers(scope.get("headers", ()), decode=True))

    def __getitem__(self, key: str) -> object | None:
        """
        Get a cached override value by key.

        Parameters
        ----------
        key : str
            Specify the override key.

        Returns
        -------
        object | None
            Return the stored value, or ``None`` when absent.
        """
        # Read from override storage.
        return self.__overrides.get(key)

    def __setitem__(self, key: str, value: object) -> None:
        """
        Set a cached override value by key.

        Parameters
        ----------
        key : str
            Specify the override key.
        value : object
            Provide the value to store.

        Returns
        -------
        None
            Return ``None``.
        """
        # Write to override storage.
        self.__overrides[key] = value

    def __contains__(self, key: str) -> bool:
        """
        Check whether an override key exists.

        Parameters
        ----------
        key : str
            Specify the override key.

        Returns
        -------
        bool
            Return ``True`` when the key exists, else ``False``.
        """
        # Perform direct key-membership lookup.
        return key in self.__overrides

    def __delitem__(self, key: str) -> None:
        """
        Delete an override value by key.

        Parameters
        ----------
        key : str
            Specify the override key.

        Returns
        -------
        None
            Return ``None``.
        """
        # Remove key safely if present.
        self.__overrides.pop(key, None)

    def client(self) -> str | None:
        """
        Get the remote client IP from the ASGI scope.

        Returns
        -------
        str | None
            Return the client IP, or ``None`` when unavailable.
        """
        # Return cached value when already resolved.
        c = self.__client
        if c is not _MISSING:
            return c

        # Read ASGI client tuple: (host, port) or None.
        raw = self.__scope.get("client")
        if not raw:
            self.__client = None
            return None

        ip: str = raw[0]
        self.__client = ip
        # Persist resolved client and port for merged scope reads.
        self.__overrides["client"] = ip
        self.__overrides["port"] = int(raw[1])
        return ip

    def setClient(self, ip: str) -> None:
        """
        Set the remote client address.

        Parameters
        ----------
        ip : str
            Provide the client IP value.

        Returns
        -------
        None
            Return ``None``.
        """
        # Keep override storage and cached slot synchronized.
        self.__overrides["client"] = ip
        self.__client = ip

    def scheme(self) -> str | None:
        """
        Get the URL scheme.

        Returns
        -------
        str | None
            Return the scheme, or ``None`` when missing.
        """
        # Prefer override value, then fallback to original scope.
        v = self.__overrides.get("scheme")
        return v if v is not None else self.__scope.get("scheme")

    def setScheme(self, value: str) -> None:
        """
        Set the URL scheme.

        Parameters
        ----------
        value : str
            Provide the scheme, such as ``"http"`` or ``"https"``.

        Returns
        -------
        None
            Return ``None``.
        """
        # Persist scheme override.
        self.__overrides["scheme"] = value

    def method(self) -> str | None:
        """
        Get the HTTP method.

        Returns
        -------
        str | None
            Return the HTTP method, or ``None`` when missing.
        """
        # Prefer override value, then fallback to original scope.
        v = self.__overrides.get("method")
        return v if v is not None else self.__scope.get("method")

    def path(self) -> str | None:
        """
        Get the request path.

        Returns
        -------
        str | None
            Return the request path, or ``None`` when missing.
        """
        # Read path directly from original scope.
        return self.__scope.get("path")

    def headers(self) -> Headers:
        """Return the normalized headers for this request.

        Returns
        -------
        orionis.http.payload.estructures.headers.Headers
            The headers parsed when this adapter was constructed.
        """
        return self._headers

    def setState(self, key: str, value: Any) -> None:
        """
        Set an arbitrary override state value.

        Parameters
        ----------
        key : str
            Specify the key to set.
        value : typing.Any
            Provide the value to store.

        Returns
        -------
        None
            Return ``None``.
        """
        # Store custom state in override mapping.
        self.__overrides[key] = value

    def getScope(self) -> dict:
        """
        Get the adjusted ASGI scope dictionary.

        Returns
        -------
        dict
            Return original scope merged with overrides.
        """
        # Return the original scope when no values have been overridden.
        if not self.__overrides:
            return self.__scope

        # Merge scope and overrides into a new mapping.
        return {**self.__scope, **self.__overrides}
