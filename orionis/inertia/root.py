"""Render the application's HTML shell independently of page serialization."""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TYPE_CHECKING

from markupsafe import Markup

if TYPE_CHECKING:
    from orionis.view.contracts.engine import IViewEngine

_HEAD = Markup("<!--orionis:inertia-head-->")
"""Mark the position of the trusted page metadata and asset tags."""
_APP = Markup("<!--orionis:inertia-app-->")
"""Mark the position of the serialized page and application root."""


class Mounts(HTMLParser):
    """Count actual mount elements and scripts, ignoring comments and text."""

    def __init__(self, root_id: str) -> None:
        """Inspect one HTML document without sharing state across visits.

        Parameters
        ----------
        root_id : str
            Mount identifier shared by the server and client.

        Returns
        -------
        None
            Initialize the counters for this document.
        """
        super().__init__(convert_charrefs=False)
        self.root_id = root_id
        """Expected client mount identifier."""
        self.mounts = 0
        """Number of elements using the expected mount identifier."""
        self.scripts = 0
        """Number of bootstrap scripts with a page data attribute."""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Match decoded attributes independently of quoting, order and casing.

        Parameters
        ----------
        tag : str
            Normalized element name.
        attrs : list[tuple[str, str | None]]
            Attribute names and their decoded values.

        Returns
        -------
        None
            Update the mount and script counters for the parsed element.
        """
        for name, value in attrs:
            if name == "id" and value == self.root_id:
                self.mounts += 1
            if tag == "script" and name == "data-page":
                self.scripts += 1


class _Slots(Mounts):
    """Check the view structure before inserting any request data."""

    def __init__(self, root_id: str) -> None:
        """Initialize validation for a single HTML document.

        Parameters
        ----------
        root_id : str
            Mount identifier reserved for Orionis.

        Returns
        -------
        None
            Track the current section and the two required markers.
        """
        super().__init__(root_id)
        self.section = ""
        """Track the active head or body section."""
        self.inert_depth = 0
        """Count nested templates and script-disabled fallback containers."""
        self.slots: list[tuple[str, str]] = []
        """Record visible insertion markers in document order."""

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]],
    ) -> None:
        """Track the current section and any inert HTML containers.

        Parameters
        ----------
        tag : str
            Opening element.
        attrs : list
            Parsed HTML attributes.

        Returns
        -------
        None
            Remember the current head or body.
        """
        super().handle_starttag(tag, attrs)
        if tag in {"template", "noscript"}:
            self.inert_depth += 1
        elif not self.inert_depth and tag in {"head", "body"}:
            self.section = tag

    def handle_endtag(self, tag: str) -> None:
        """Leave a completed document section.

        Parameters
        ----------
        tag : str
            Closing element.

        Returns
        -------
        None
            Clear the section when its closing tag arrives.
        """
        if self.inert_depth and tag in {"template", "noscript"}:
            self.inert_depth -= 1
        elif not self.inert_depth and tag == self.section:
            self.section = ""

    def handle_comment(self, data: str) -> None:
        """Record only real HTML comments emitted by the two view variables.

        Parameters
        ----------
        data : str
            Comment contents without delimiters.

        Returns
        -------
        None
            Preserve the section and order for validation.
        """
        if not self.inert_depth and data in {
            "orionis:inertia-head", "orionis:inertia-app",
        }:
            self.slots.append((self.section, data))


@dataclass(frozen=True, slots=True)
class RootView:
    """Bind a trusted application view to the native asynchronous view engine."""

    engine: IViewEngine
    """Render views using the application's configured loader and cache."""
    name: str
    """Identify the view using the application's normal view notation."""
    root_id: str
    """Reserve the same mount for browser rendering and hydration."""

    async def render(self) -> tuple[bytes, bytes, bytes]:
        """Render the outer document without exposing page properties to Jinja.

        Returns
        -------
        tuple[bytes, bytes, bytes]
            UTF-8 fragments surrounding the trusted head and application content.

        Raises
        ------
        ValueError
            If a marker is missing, duplicated or outside its document section.
        """
        html = await self.engine.render(
            self.name, {"inertia_head": _HEAD, "inertia_app": _APP},
        )
        parser = _Slots(self.root_id)
        parser.feed(html)
        parser.close()
        if parser.mounts or parser.scripts:
            message = (
                "The Inertia root view must leave the mount and page data to Orionis."
            )
            raise ValueError(message)
        expected = [("head", "orionis:inertia-head"), ("body", "orionis:inertia-app")]
        if (
            parser.slots != expected
            or html.count(_HEAD) != 1
            or html.count(_APP) != 1
        ):
            message = (
                "Place {{ inertia_head }} in <head> and {{ inertia_app }} in "
                "<body> exactly once in the Inertia root view."
            )
            raise ValueError(message)
        prefix, _, rest = html.partition(_HEAD)
        middle, _, suffix = rest.partition(_APP)
        return prefix.encode(), middle.encode(), suffix.encode()
