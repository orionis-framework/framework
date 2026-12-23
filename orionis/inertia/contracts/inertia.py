"""Define the request-local Inertia page operations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from collections.abc import Mapping
    from orionis.http.responses import Response


class IInertia(ABC):
    """Describe the page, validation and navigation operations of a visit."""

    __slots__ = ()
    """Leave per-request state to concrete implementations."""

    @abstractmethod
    def share(self, values: Mapping[str, object]) -> Self:
        """Share properties for the current visit.

        Parameters
        ----------
        values : collections.abc.Mapping[str, object]
            Public values or producers with unique keys.

        Returns
        -------
        typing.Self
            Current renderer for further operations.
        """
        ...

    @abstractmethod
    def flash(self, key: str, value: object) -> Self:
        """Attach a notice to the current page or its redirect.

        Parameters
        ----------
        key : str
            Public notice name.
        value : object
            JSON-serializable notice value.

        Returns
        -------
        typing.Self
            Current renderer for further operations.
        """
        ...

    @abstractmethod
    def withErrors(
        self,
        errors: Mapping[str, str],
        *,
        bag: str = "default",
    ) -> Self:
        """Attach field errors to the page or its next local redirect.

        Parameters
        ----------
        errors : collections.abc.Mapping[str, str]
            Public messages indexed by field.
        bag : str, optional
            Target error bag.

        Returns
        -------
        typing.Self
            Current renderer for further operations.
        """
        ...

    @abstractmethod
    def redirect(self, path: str) -> Response:
        """Redirect to a local path with a follow-up GET.

        Parameters
        ----------
        path : str
            Application-relative destination.

        Returns
        -------
        Response
            HTTP 303 redirect.
        """
        ...

    @abstractmethod
    def back(self, *, fallback: str) -> Response:
        """Return to a verified previous page or a local fallback.

        Parameters
        ----------
        fallback : str
            Local destination when the previous page is unavailable.

        Returns
        -------
        Response
            HTTP 303 redirect.
        """
        ...

    @abstractmethod
    def location(self, url: str) -> Response:
        """Open a document at a local path or approved HTTPS origin.

        Parameters
        ----------
        url : str
            Allowed document destination.

        Returns
        -------
        Response
            Document redirect or Inertia location response.
        """
        ...

    @abstractmethod
    def fragment(self, path: str) -> Response:
        """Navigate to a local path with a fragment.

        Parameters
        ----------
        path : str
            Application-relative destination with a fragment.

        Returns
        -------
        Response
            Navigation response for the current visit type.
        """
        ...

    @abstractmethod
    async def render(  # noqa: PLR0913
        self,
        component: str,
        props: Mapping[str, object] | None = None,
        *,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
        clear_history: bool = False,
        preserve_fragment: bool = False,
    ) -> Response:
        """Render a component as an HTML document or an Inertia JSON page.

        Parameters
        ----------
        component : str
            Client component name.
        props : collections.abc.Mapping[str, object], optional
            Authorized page properties or producers.
        status : int, optional
            HTTP 200 or an error status.
        headers : collections.abc.Mapping[str, str], optional
            Additional response headers outside the Inertia protocol.
        clear_history : bool, optional
            Request a new client history key.
        preserve_fragment : bool, optional
            Ask the client to retain the URL fragment.

        Returns
        -------
        Response
            Negotiated page, version reload or delivery failure.
        """
        ...
