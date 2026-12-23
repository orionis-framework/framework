# ruff: noqa: PYI021
# Document the scoped facade operations for editor tooltips.
"""Declare the typed facade for the current Inertia visit."""

from collections.abc import Mapping
from orionis.container.facades.facade import ScopedFacade
from orionis.http.responses import Response
from orionis.inertia.contracts import IInertia

class Inertia(ScopedFacade):
    """Render pages and navigate using the active request's Inertia service."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IInertia]:
        """Return the service key shared with dependency injection.

        Returns
        -------
        type[IInertia]
            Inertia renderer registered for page requests.
        """

    @classmethod
    def scopedInstance(cls) -> IInertia:
        """Return the renderer bound to the active page request.

        Returns
        -------
        IInertia
            Renderer shared by this request's middleware and action.
        """

    @classmethod
    async def resolve(cls, *_args: object, **_kwargs: object) -> IInertia:
        """Resolve the renderer for the current visit.

        Parameters
        ----------
        *_args : object
            Ignored positional arguments.
        **_kwargs : object
            Ignored keyword arguments.

        Returns
        -------
        IInertia
            Renderer owned by the active request.
        """

    @classmethod
    def share(cls, values: Mapping[str, object]) -> IInertia:
        """Share properties for the current visit.

        Parameters
        ----------
        values : collections.abc.Mapping[str, object]
            Public values or producers with unique keys.

        Returns
        -------
        IInertia
            Current renderer for further operations.
        """

    @classmethod
    def flash(cls, key: str, value: object) -> IInertia:
        """Attach a notice to the current page or its redirect.

        Parameters
        ----------
        key : str
            Public notice name.
        value : object
            JSON-serializable notice value.

        Returns
        -------
        IInertia
            Current renderer for further operations.
        """

    @classmethod
    def withErrors(
        cls,
        errors: Mapping[str, str],
        *,
        bag: str = "default",
    ) -> IInertia:
        """Attach field errors to the page or its next local redirect.

        Parameters
        ----------
        errors : collections.abc.Mapping[str, str]
            Public messages indexed by field.
        bag : str, optional
            Target error bag.

        Returns
        -------
        IInertia
            Current renderer for further operations.
        """

    @classmethod
    def redirect(cls, path: str) -> Response:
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

    @classmethod
    def back(cls, *, fallback: str) -> Response:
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

    @classmethod
    def location(cls, url: str) -> Response:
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

    @classmethod
    def fragment(cls, path: str) -> Response:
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

    @classmethod
    async def render(
        cls,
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
