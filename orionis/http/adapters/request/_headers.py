"""Share normalized headers and per-request content negotiation between transports."""

from typing import TYPE_CHECKING
from orionis.http.adapters.request.contracts.transport import TransportAdapter

if TYPE_CHECKING:
    from orionis.http.payload.estructures.headers import Headers


class RequestHeadersAdapter(TransportAdapter):
    """Implement header access for the built-in HTTP transports."""

    __slots__ = ("__wants_json", "_headers")
    """Store the normalized headers and the cached Accept decision."""

    def __init__(self, headers: Headers) -> None:
        """Keep the normalized headers for the lifetime of this request.

        Parameters
        ----------
        headers : orionis.http.payload.estructures.headers.Headers
            Headers parsed from the transport scope.

        Returns
        -------
        None
            Initialize per-request header state.
        """
        self._headers = headers
        """Headers parsed from the transport's original scope."""
        self.__wants_json: bool | None = None
        """JSON preference computed on first access, including negative results."""

    def wantsJson(self) -> bool:
        """Return whether the Accept header contains a JSON media type.

        Returns
        -------
        bool
            Whether the last Accept field contains application/json or a +json subtype.
        """
        result = self.__wants_json
        if result is None:
            accept = self._headers.get("accept", "").lower()
            result = "application/json" in accept or "+json" in accept
            self.__wants_json = result
        return result

