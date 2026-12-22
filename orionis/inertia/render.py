"""Render a page once inside the authorized request scope."""

from __future__ import annotations

import inspect
import re
from http import HTTPStatus
from typing import TYPE_CHECKING, Self

from orionis.http.request import Request  # noqa: TC001
from orionis.http.responses import RedirectResponse, Response
from orionis.inertia import navigation
from orionis.inertia.document import render_document
from orionis.inertia.props import always, resolve_props
from orionis.inertia.protocol import local_target
from orionis.inertia.serialization import encode_page

if TYPE_CHECKING:
    from collections.abc import Mapping
    from orionis.inertia.state import Visit

_COMPONENT = re.compile(r"[A-Za-z0-9_@-]+(?:/[A-Za-z0-9_@-]+)*")
"""Component names accepted by the client page resolver."""
_RESERVED = frozenset(
    {
        "content-length",
        "content-type",
        "location",
        "transfer-encoding",
        "set-cookie",
        "cache-control",
        "precognition",
        "connection",
    },
)
"""Response headers reserved for HTTP framing and visit negotiation."""


async def respond(
    visit: Visit,
    page: dict,
    *,
    status: int,
    headers: dict[str, str],
) -> Response:
    """
    Use the same JSON bytes for HTML, hydration and regular visits.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    page : dict
        Authorized page data prepared for the client.
    status : int
        HTTP status code of the response.
    headers : dict[str, str]
        Application headers to add to the page response.

    Returns
    -------
    orionis.http.Response
        Document, JSON page or unavailable-renderer response.
    """
    runtime = visit.runtime
    config = runtime.config
    payload = encode_page(
        page,
        max_bytes=config.max_page_bytes,
        preserve_big_integers=config.preserve_big_integers,
    )
    if visit.inertia:
        headers["X-Inertia"] = "true"
        headers["Content-Type"] = "application/json; charset=utf-8"
        return Response(payload, status, headers, media_type="application/json")
    rendered = None
    if (
        runtime.renderer
        and status == HTTPStatus.OK
        and (not visit.nonce or config.ssr_required)
    ):
        from orionis.inertia.ssr import RenderError  # noqa: PLC0415

        try:
            rendered = await runtime.renderer.render(payload, root_id=config.root_id)
        except RenderError:
            return Response(status_code=503)
    document = render_document(
        payload,
        runtime.assets,
        root_id=config.root_id,
        ssr=rendered,
        clean_visit=bool(visit.nonce),
        head=visit.head,
        wrapper=await runtime.root_view.render() if runtime.root_view else None,
    )
    headers["Content-Type"] = "text/html; charset=utf-8"
    return Response(document, status, headers, media_type="text/html")


class Inertia:
    """Expose page operations to an injected action in one HTTP request."""

    __slots__ = ("_visit",)
    """Retain only a reference to this request's visit."""

    def __init__(self, request: Request) -> None:
        """
        Require an active page selected by the compiled HTTP router.

        Parameters
        ----------
        request : Request
            Incoming HTTP request being processed.

        Returns
        -------
        None
            Associate the renderer with the selected page action.
        """
        if not hasattr(request.state, "_page_visit"):
            message = "Inject Inertia only on routes from withRouting(inertia=...)."
            raise RuntimeError(message)
        self._visit: Visit = request.state._page_visit  # noqa: SLF001
        """Request-local page data owned by the active HTTP dispatch."""

    def _mutable(self) -> Visit:
        """Reject ambiguous changes after a page was rendered.

        Returns
        -------
        orionis.inertia.state.Visit
            Current unsealed visit, ready to accept page properties.
        """
        if self._visit.sealed:
            message = "This page has already been rendered."
            raise RuntimeError(message)
        return self._visit

    def share(self, values: Mapping[str, object]) -> Self:
        """Share values or deferred producers for this visit only.

        Parameters
        ----------
        values : collections.abc.Mapping[str, object]
            Public properties or producers with unique names.

        Returns
        -------
        typing.Self
            This renderer with the additional shared properties.
        """
        shared = self._mutable().shared
        if "errors" in values or shared.keys() & values.keys():
            message = "Duplicate or reserved shared page property."
            raise ValueError(message)
        shared.update(values)
        return self

    def flash(self, key: str, value: object) -> Self:
        """Deliver a public notice on the current page or its redirect.

        Parameters
        ----------
        key : str
            Public name in the page flash object.
        value : object
            Public JSON value, subject to the transfer and page size limits.

        Returns
        -------
        typing.Self
            This renderer with the notice attached.
        """
        if not key or key in {"__proto__", "constructor", "prototype"}:
            message = "Invalid flash key."
            raise ValueError(message)
        self._mutable().flash[key] = value
        return self

    def withErrors(self, errors: Mapping[str, str], *, bag: str = "default") -> Self:
        """Attach public field messages to a page or its next local redirect.

        Parameters
        ----------
        errors : collections.abc.Mapping[str, str]
            Public validation messages indexed by field name.
        bag : str, optional
            Form name. The default bag honors the visit's error bag header.

        Returns
        -------
        typing.Self
            This renderer with the requested errors attached.
        """
        self._mutable().addErrors(errors, bag=bag)
        return self

    def redirect(self, path: str) -> Response:
        """
        Return a same-site redirect with an explicit follow-up GET.

        Parameters
        ----------
        path : str
            Application-relative path of the destination.

        Returns
        -------
        orionis.http.Response
            HTTP 303 with a local Location header.
        """
        return RedirectResponse(local_target(path), status_code=303)

    def back(self, *, fallback: str) -> Response:
        """
        Return to a verified previous page or a local fallback.

        Parameters
        ----------
        fallback : str
            Local path to use when no valid referrer is available.

        Returns
        -------
        orionis.http.Response
            HTTP 303 to the verified previous GET page or the fallback.
        """
        return self.redirect(navigation.back(self._visit, fallback))

    def location(self, url: str) -> Response:
        """
        Open a document at a local path or approved HTTPS origin.

        Parameters
        ----------
        url : str
            Local destination or explicitly allowed external URL.

        Returns
        -------
        orionis.http.Response
            Document redirect or an Inertia location control response.
        """
        return navigation.location(self._visit, url)

    def fragment(self, path: str) -> Response:
        """
        Navigate to a same-application URI with a fragment.

        Parameters
        ----------
        path : str
            Application-relative path of the destination.

        Returns
        -------
        orionis.http.Response
            Fragment navigation compatible with the current visit type.
        """
        return navigation.location(self._visit, path, fragment=True)

    async def _data(self, component: str, props: Mapping[str, object]) -> dict:
        """
        Resolve the page properties selected for this visit.

        Parameters
        ----------
        component : str
            Client component selected by the page action.
        props : Mapping[str, object]
            Page properties supplied by the action.

        Returns
        -------
        dict
            Resolved page envelope and client-side property metadata.
        """
        visit = self._visit
        runtime = visit.runtime
        if runtime.shared:
            provider = await runtime.app.build(runtime.shared)
            definitions = provider.props(visit.request)
            self.share(
                await definitions if inspect.isawaitable(definitions) else definitions,
            )
        if "errors" in props or props.keys() & visit.shared.keys():
            message = "Duplicate or reserved page property."
            raise ValueError(message)
        visit.sealed = True
        values = {**visit.shared, **props, "errors": always(visit.errors)}
        metadata = {}
        if runtime.config.live:
            from orionis.inertia.listeners import extract_live  # noqa: PLC0415

            metadata = extract_live(values)
        resolved, extra = await resolve_props(
            component,
            values,
            visit.request.headers if visit.inertia else {},
            shared_keys=(*visit.shared, "errors"),
        )
        if visit.diagnostic:
            visit.diagnostic.update(
                component=component,
                props={key: {"shared": key in visit.shared} for key in resolved},
            )
        return {
            "component": component,
            "props": resolved,
            "url": visit.publicUrl(),
            "version": runtime.assets.version,
            **extra,
            **metadata,
        }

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
        """Render an authorized component, negotiating HTML or a JSON visit.

        Parameters
        ----------
        component : str
            Name resolved by the application's client adapter.
        props : collections.abc.Mapping[str, object], optional
            Authorized properties, producers and client metadata declarations.
        status : int, optional
            Successful status 200 or an HTTP error status.
        headers : collections.abc.Mapping[str, str], optional
            Additional headers that do not override protocol or framing metadata.
        clear_history : bool, optional
            Request a new client history key at an identity boundary.
        preserve_fragment : bool, optional
            Ask the client to retain the URL fragment.

        Returns
        -------
        orionis.http.Response
            The negotiated page, version reload or delivery failure.
        """
        visit = self._mutable()
        if not _COMPONENT.fullmatch(component) or not (
            status == HTTPStatus.OK or 400 <= status <= 599  # noqa: PLR2004
        ):
            message = "Expected a component path and success or error status."
            raise ValueError(message)
        extra = {name.lower(): value for name, value in (headers or {}).items()}
        if _RESERVED.intersection(extra) or any(
            k.startswith("x-inertia") for k in extra
        ):
            message = "Page headers cannot override transport or protocol metadata."
            raise ValueError(message)
        if status == HTTPStatus.OK:
            conflict = navigation.version_change(visit)
            if conflict:
                visit.sealed = True
                return conflict
            if not await visit.read():
                return Response(status_code=410)
        page = await self._data(component, props or {})
        if visit.flash:
            page["flash"] = visit.flash
        flags = {
            "encryptHistory": visit.runtime.config.encrypt_history,
            "clearHistory": clear_history,
            "preserveFragment": preserve_fragment,
        }
        page.update({name: True for name, enabled in flags.items() if enabled})
        response = await respond(visit, page, status=status, headers=extra)
        if response.getStatusCode() == HTTPStatus.OK:
            visit.rendered = response
        return response
