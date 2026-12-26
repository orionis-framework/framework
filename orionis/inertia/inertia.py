"""Render a page once inside the authorized request scope."""

from __future__ import annotations

import inspect
import re
from http import HTTPStatus
from itertools import islice
from typing import TYPE_CHECKING, Self

from orionis.inertia.contracts import IInertia
from orionis.http.responses import RedirectResponse, Response
from orionis.inertia.http import navigation
from orionis.inertia.rendering.response import respond
from orionis.inertia.properties.declarations import always
from orionis.inertia.properties.resolver import resolve_props
from orionis.inertia.http.protocol import local_target
from orionis.inertia.http.visit import Visit  # noqa: TC001 - runtime service annotation

if TYPE_CHECKING:
    from collections.abc import Mapping

_COMPONENT = re.compile(r"[A-Za-z0-9_@-]+(?:/[A-Za-z0-9_@-]+)*")
"""Component names accepted by the client page resolver."""
_MAX_ERROR_STATUS = 599
"""Upper bound for a client or server error status."""
_DIAGNOSTIC_LIMIT = 128
"""Bound both the count and the length of property names in a diagnostic record."""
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


class Inertia(IInertia):
    """Provide page operations for a single Inertia visit."""

    __slots__ = ("_visit",)
    """Retain only a reference to this request's visit."""

    def __init__(self, visit: Visit) -> None:
        """Use the visit owned by the HTTP dispatcher.

        Parameters
        ----------
        visit : Visit
            Page state for the current request.

        Returns
        -------
        None
            Keep page operations bound to this visit.
        """
        self._visit = visit
        """Visit shared by the controller and its request-scoped facade."""

    def _mutable(self) -> Visit:
        """Reject ambiguous changes after a page was rendered.

        Returns
        -------
        orionis.inertia.http.visit.Visit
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
        self._mutable().addShared(values)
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
        props : collections.abc.Mapping[str, object]
            Page properties supplied by the action.

        Returns
        -------
        dict
            Resolved page envelope and client-side property metadata.
        """
        visit = self._visit
        runtime = visit.runtime
        if runtime.config.translations:
            visit.addShared({"i18n": always(runtime.translations)})
        if runtime.shared:
            provider = await runtime.app.build(runtime.shared)
            definitions = provider.props(visit.request)
            visit.addShared(
                await definitions if inspect.isawaitable(definitions) else definitions,
            )
        if "errors" in props or not visit.shared.keys().isdisjoint(props):
            message = "Duplicate or reserved page property."
            raise ValueError(message)
        values = {**visit.shared, **props, "errors": always(visit.errors)}
        metadata = {}
        if runtime.config.live:
            from orionis.inertia.properties.listeners import extract_live  # noqa: PLC0415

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
                props={
                    key: {"shared": key in visit.shared}
                    for key in islice(resolved, _DIAGNOSTIC_LIMIT)
                    if len(key) <= _DIAGNOSTIC_LIMIT
                },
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
        if not visit.authorized:
            message = "Render a page only after route middleware has authorized it."
            raise RuntimeError(message)
        if not _COMPONENT.fullmatch(component) or not (
            status == HTTPStatus.OK
            or HTTPStatus.BAD_REQUEST <= status <= _MAX_ERROR_STATUS
        ):
            message = "Expected a component path and success or error status."
            raise ValueError(message)
        extra = {name.lower(): value for name, value in (headers or {}).items()}
        if _RESERVED.intersection(extra) or any(
            k.startswith("x-inertia") for k in extra
        ):
            message = "Page headers cannot override transport or protocol metadata."
            raise ValueError(message)
        # Reserve this render before any asynchronous transfer or provider lookup.
        visit.sealed = True
        if status == HTTPStatus.OK:
            conflict = navigation.version_change(visit)
            if conflict:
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
