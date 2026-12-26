"""Enforce baseline HTTP security policies on every request."""

from __future__ import annotations
import re
from ipaddress import IPv6Address
from typing import TYPE_CHECKING
from orionis.foundation.config.http.entitites.security import HTTPSecurity

if TYPE_CHECKING:
    from orionis.http.adapters.request.contracts.transport import TransportAdapter
    from orionis.http.default.contracts.responses import IDefaultResponses
    from orionis.http.responses import Response


_AUTHORITY = re.compile(
    r"(?:([\w-]+(?:\.[\w-]+)*\.?)|\[([a-fA-F\d:.]+)\])(?::(\d{1,5}))?",
    re.ASCII,
)
"""Match a complete hostname or bracketed IPv6 address and optional port."""
_MAX_PORT = 65_535
"""Largest transport port accepted in the Host header."""


class SecurityMiddleware:
    """
    Enforce baseline HTTP security policies on every request.

    The following checks are always active and are not configurable:

    - CRLF-injection detection in header names and values.
    - Rejection of requests carrying more than one ``Host`` header.

    Host allowlist validation runs only when ``allowed_hosts`` is
    configured with an explicit list of host names.
    """

    __slots__ = (
        "__allowed_host_suffixes",
        "__allowed_hosts",
        "__default_responses",
        "__enforce_hosts",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        config: dict,
        default_responses: IDefaultResponses,
    ) -> None:
        """
        Initialize the middleware with the given security configuration.

        Parameters
        ----------
        config : dict
            A dictionary whose keys must match ``HTTPSecurity`` fields.
        default_responses : orionis.http.default.contracts.responses.IDefaultResponses
            Predefined default responses for common HTTP errors.

        Returns
        -------
        None
            Initialize the middleware with the given security configuration.
        """
        # Validate the raw configuration through the entity dataclass.
        cfg = HTTPSecurity(**config)

        # Separate exact host names from wildcard subdomain suffixes.
        exact: set[str] = set()
        suffixes: list[str] = []
        if isinstance(cfg.allowed_hosts, list):
            for entry in cfg.allowed_hosts:
                host = entry.strip().lower()
                if not host:
                    continue
                if host.startswith("*."):
                    # '*.example.com' matches any subdomain and the
                    # bare domain itself.
                    suffixes.append(host[1:])
                    exact.add(host[2:])
                else:
                    exact.add(host)
        self.__allowed_hosts: frozenset[str] = frozenset(exact)
        """Allowed hosts produced by ``frozenset``."""
        self.__allowed_host_suffixes: tuple[str, ...] = tuple(suffixes)
        """Allowed host suffixes produced by ``tuple``."""

        # Host validation is skipped entirely when no allowlist is set.
        self.__enforce_hosts: bool = bool(exact or suffixes)
        """Host validation is skipped entirely when no allowlist is set."""

        # Store the default responses for use in the handler.
        self.__default_responses = default_responses
        """Predefined default responses for common HTTP errors."""

    @staticmethod
    def __extractHostname(raw_host: str) -> str | None:
        """Validate the complete authority before stripping its optional port.

        Handles both ``host:port`` and IPv6 literals such as
        ``[::1]:8000``.

        Parameters
        ----------
        raw_host : str
            The raw ``Host`` header value.

        Returns
        -------
        str | None
            Lowercase hostname or IPv6 literal, or None for malformed input.
        """
        authority = _AUTHORITY.fullmatch(raw_host.strip(" \t"))
        if authority is None:
            return None
        name, literal, port = authority.groups()
        if port is not None and int(port) > _MAX_PORT:
            return None
        if name is not None:
            return name.lower()
        try:
            IPv6Address(literal)
        except ValueError:
            return None
        return literal.lower()

    def __isAllowedHost(self, host: str) -> bool:
        """Check a hostname against the configured allowlist.

        Parameters
        ----------
        host : str
            Lowercase hostname without the port component.

        Returns
        -------
        bool
            ``True`` when the host matches an exact entry or a
            wildcard subdomain pattern; ``False`` otherwise.
        """
        if host in self.__allowed_hosts:
            return True

        # Fall back to wildcard subdomain suffix matching.
        return host.endswith(self.__allowed_host_suffixes)

    async def handle(
        self,
        adapter: TransportAdapter,
    ) -> Response | None:
        """
        Inspect the incoming request and enforce all security policies.

        Runs three sequential checks in order: CRLF-injection
        detection, duplicate Host header guard, and host allowlist
        validation.  Returns a ``Response`` on the first violation, or
        ``None`` when all checks pass.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Transport abstraction providing header access and
            client-preference detection.

        Returns
        -------
        orionis.http.Response | None
            An HTTP error response when a check fails, or ``None``
            when the request is considered safe to proceed.
        """
        # Resolve the headers structure once for the whole handler.
        headers = adapter.headers()

        # 1. Reject headers that contain bare CR or LF (CRLF injection).
        if headers.hasInvalidFormat():
            return await self.__default_responses.error(
                status_code=400,
                content="Invalid header format.",
                expects_json=adapter.wantsJson(),
            )

        # 2. Reject requests that carry more than one Host header.
        if headers.count("host") > 1:
            return await self.__default_responses.error(
                status_code=400,
                content="Multiple Host headers not allowed.",
                expects_json=adapter.wantsJson(),
            )

        # 3. Validate Host against the allowlist (strip port, lowercase).
        if self.__enforce_hosts:
            host = self.__extractHostname(headers.get("host", ""))
            if host is None or not self.__isAllowedHost(host):
                return await self.__default_responses.error(
                    status_code=400,
                    content="Host header not allowed.",
                    expects_json=adapter.wantsJson(),
                )

        # All checks passed; allow the request to proceed.
        return None
