"""Isolate page data and mediate one-consumer transfers across redirects."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from orionis.auth.context.functions import current_auth_context
from orionis.http.responses import Response
from orionis.inertia.http.navigation import back, inherit, page_target
from orionis.inertia.http.protocol import (
    VisitError,
    local_target,
    transfer_url,
    validate_bag,
)
from orionis.inertia.rendering.serialization import encode_page

if TYPE_CHECKING:
    from collections.abc import Mapping
    from orionis.http.request import Request
    from orionis.http.routes.entities.compiled_route import CompiledPageRoute
    from orionis.inertia.http.dispatcher import PageRuntime

_MAX_HOPS = 5
"""Maximum redirects allowed while forwarding a single transfer."""


@dataclass(slots=True)
class Visit:
    """Keep all user-specific state inside one request scope."""

    runtime: PageRuntime
    """Page services prepared once for the active HTTP kernel."""
    request: Request
    """Request owning this visit and its session."""
    route: CompiledPageRoute
    """Compiled page action selected for the current request."""
    path: str
    """Application-local path and public query without transfer data."""
    nonce: str | None
    """Opaque correlation value received with a redirect, if present."""
    inertia: bool
    """Whether the client requested an Inertia representation."""
    prefetch: bool
    """Whether the browser is fetching a speculative navigation."""
    flash: dict = field(default_factory=dict)
    """Public notices for the rendered page or a later redirect."""
    errors: dict = field(default_factory=dict)
    """Public validation messages grouped by field or form."""
    shared: dict = field(default_factory=dict)
    """Shared property declarations limited to this visit."""
    rendered: Response | None = None
    """Original successful page response eligible for delivery."""
    document_redirect: Response | None = None
    """Explicit document redirect already checked by the application."""
    pending: str | None = None
    """Audience key for a provisional transfer awaiting a claim."""
    hops: int = 0
    """Number of redirects traversed by the current transfer."""
    sealed: bool = False
    """Whether property declarations are closed for this response."""
    authorized: bool = False
    """Whether route middleware admitted this visit to its action."""
    default_errors: bool = False
    """Whether default validation messages take precedence over named bags."""
    head: str = ""
    """Trusted document head markup prepared for this visit."""
    diagnostic: dict | None = None
    """Optional development metadata without request or response bodies."""

    def publicUrl(self) -> str:
        """Include a trusted application mount but never a transfer key.

        Returns
        -------
        str
            Public page URL including any application mount.
        """
        return urlsplit(self.request.baseUrl).path.rstrip("/") + self.path

    def addShared(self, values: Mapping[str, object]) -> None:
        """Add public properties without overwriting existing declarations.

        Parameters
        ----------
        values : Mapping[str, object]
            Shared declarations from middleware or the configured provider.

        Returns
        -------
        None
            Store the validated declarations for this visit only.
        """
        if "errors" in values or not self.shared.keys().isdisjoint(values):
            message = "Duplicate or reserved shared page property."
            raise ValueError(message)
        self.shared.update(values)

    def addErrors(self, errors: Mapping[str, str], *, bag: str = "default") -> None:
        """Prefer default errors and honor the requesting form's bag name.

        Parameters
        ----------
        errors : Mapping[str, str]
            Field names mapped to public validation messages.
        bag : str
            Form name or the default error collection.

        Returns
        -------
        None
            Merge the selected public messages into the current visit.
        """
        validate_bag(bag)
        if not all(
            isinstance(field, str) and field and isinstance(value, str)
            for field, value in errors.items()
        ):
            message = "Field errors require nonempty names and public text messages."
            raise TypeError(message)
        if bag == "default":
            if not self.default_errors:
                self.errors.clear()
            self.default_errors = True
            bag = self.request.headers.get("x-inertia-error-bag", "")
        elif self.default_errors:
            return
        fields = self.errors.setdefault(bag, {}) if bag else self.errors
        fields.update(errors)

    def returnPath(self) -> str:
        """Choose a declared return page or a verified same-origin reference.

        Returns
        -------
        str
            Verified application-local destination for a return visit.
        """
        if self.route.page_form:
            return self.route.page_form[0]
        return back(self, self.path)

    def deliveryKey(self, target: str, nonce: str) -> str:
        """Bind delivery to the same application, account and destination.

        Parameters
        ----------
        target : str
            Normalized page destination without a fragment.
        nonce : str
            Opaque random identifier for this transfer.

        Returns
        -------
        str
            Audience data for the session-bound transfer key.
        """
        identity = current_auth_context().identifier()
        return repr((self.request.baseUrl, identity, target, nonce))

    async def read(self) -> bool:
        """Look up an authorized GET transfer without consuming it on errors.

        Returns
        -------
        bool
            Whether the request can proceed with its authorized transfer.
        """
        if not self.authorized:
            return False
        if not self.nonce or self.request.method != "GET" or self.prefetch:
            return True
        key = self.deliveryKey(self.path, self.nonce)
        data = await self.runtime.sessions.peek(self.request.state.session, key)
        if data is None:
            return False
        self.pending = key
        self.flash.update(data["flash"])
        self.errors.update(data["errors"])
        self.hops = data["hops"]
        return True

    async def complete(self, response: Response) -> Response:
        """Publish only after session persistence and claim only the chosen page.

        Parameters
        ----------
        response : Response
            Selected response after middleware and session commit.

        Returns
        -------
        Response
            Final response after any required claim or publication.
        """
        if not self.authorized:
            return response
        if self.pending:
            return await self._deliver(response, self.pending)
        if response.getStatusCode() not in (301, 302, 303) and not response.hasHeader(
            "x-inertia-redirect",
        ):
            return response
        if self.nonce and not await self.read():
            return inherit(Response(status_code=410), response)
        if not self.flash and not self.errors:
            return response
        return await self._publish(response)

    async def _deliver(self, response: Response, key: str) -> Response:
        """Withhold provisional data when middleware replaces or rejects the page.

        Parameters
        ----------
        response : Response
            Final response selected by the middleware.
        key : str
            Audience key for the provisional transfer.

        Returns
        -------
        Response
            Original page on a successful claim or a bodyless failure.
        """
        status = response.getStatusCode()
        if response is not self.rendered or status != HTTPStatus.OK:
            code = status if status >= HTTPStatus.BAD_REQUEST else HTTPStatus.GONE.value
            return inherit(Response(status_code=code), response)
        claimed = await self.runtime.sessions.claim(self.request.state.session, key)
        return response if claimed else inherit(Response(status_code=410), response)

    async def _publish(self, response: Response) -> Response:
        """Write an immutable transfer only for a trusted redirect target.

        Parameters
        ----------
        response : Response
            Trusted redirect selected for this visit.

        Returns
        -------
        Response
            Redirect carrying a new transfer key or a safe failure.
        """
        sessions = self.runtime.sessions
        session = self.request.state.session
        header = (
            "X-Inertia-Redirect"
            if response.hasHeader("x-inertia-redirect")
            else "Location"
        )
        target = (response.getHeader(header) or [""])[0]
        absolute = target.startswith(self.request.baseUrl.rstrip("/") + "/")
        if absolute:
            target = target[len(self.request.baseUrl.rstrip("/")) :]
        target = local_target(target)
        if self.hops >= _MAX_HOPS or not page_target(self, target):
            message = "Page transfers require an internal GET page."
            raise VisitError(message)
        data = {"flash": self.flash, "errors": self.errors, "hops": self.hops + 1}
        encode_page(data, max_bytes=16_384)
        if self.pending and not await sessions.claim(session, self.pending):
            return inherit(Response(status_code=410), response)
        nonce = secrets.token_urlsafe(32)
        key = self.deliveryKey(target.partition("#")[0], nonce)
        if not await sessions.publish(
            session,
            key,
            data,
            self.runtime.config.transfer_ttl,
        ):
            return inherit(Response(status_code=503), response)
        prefix = self.request.baseUrl.rstrip("/") if absolute else ""
        response.setHeader(header, prefix + transfer_url(target, nonce))
        return response
