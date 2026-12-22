"""Assert protocol invariants on an application's actual HTTP response."""

from __future__ import annotations

import json
from html.parser import HTMLParser
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orionis.http import Response


class _Document(HTMLParser):
    """Extract JSON as script text, independent of the runtime encoder."""

    def __init__(self, root: str) -> None:
        """
        Collect the requested root only.

        Parameters
        ----------
        root : str
            Mount element identifier expected in the HTML document.

        Returns
        -------
        None
            The parser starts with no matching elements.
        """
        super().__init__()
        self.root = root
        """Expected HTML mount identifier."""
        self.pages: list[str] = []
        """Raw JSON text of each page script matching the mount."""
        self.active = False
        """Whether the parser is inside a matching JSON script."""
        self.mounts = 0
        """Number of HTML elements carrying the expected mount ID."""

    def handle_starttag(self, tag: str, attrs: list) -> None:
        """
        Count the mount and identify the version-three data script.

        Parameters
        ----------
        tag : str
            Name of the HTML element being parsed.
        attrs : list
            Attribute pairs for the opening tag.

        Returns
        -------
        None
            The parser updates the mount count and script selection.
        """
        values = dict(attrs)
        self.mounts += values.get("id") == self.root
        self.active = (
            tag == "script"
            and values.get("data-page") == self.root
            and values.get("type") == "application/json"
        )
        if self.active:
            self.pages.append("")

    def handle_data(self, data: str) -> None:
        """
        Collect script contents exactly as the browser parses them.

        Parameters
        ----------
        data : str
            Text fragment emitted by the HTML parser.

        Returns
        -------
        None
            Matching script text is appended to the current page.
        """
        if self.active:
            self.pages[-1] += data

    def handle_endtag(self, tag: str) -> None:
        """
        End the script without collecting later document text.

        Parameters
        ----------
        tag : str
            Name of the HTML element being parsed.

        Returns
        -------
        None
            A closing script tag ends collection of the current page.
        """
        if tag == "script":
            self.active = False


def assert_page(
    response: Response,
    *,
    component: str | None = None,
    root_id: str = "app",
    status: int = 200,
) -> dict:
    """
    Check the rendered representation and return its decoded Page for assertions.

    Parameters
    ----------
    response : Response
        HTTP response produced for the current visit.
    component : str or None, optional
        Expected component name, or None to skip this check.
    root_id : str, optional
        Identifier of the application mount element.
    status : int, optional
        Expected response status code.

    Returns
    -------
    dict
        Decoded Page ready for assertions on props and protocol metadata.
    """
    if response.getStatusCode() != status:
        message = f"Expected HTTP {status}, got {response.getStatusCode()}."
        raise AssertionError(message)
    marker = response.getHeader("X-Inertia")
    vary = ",".join(response.getHeader("vary") or ()).lower()
    if "x-inertia" not in {item.strip() for item in vary.split(",")}:
        message = "Page does not vary by X-Inertia."
        raise AssertionError(message)
    body = response.getBody() or b""
    if marker == ["true"] and response.getMediaType() == "application/json":
        page = json.loads(body)
    elif marker is None and response.getMediaType() == "text/html":
        parser = _Document(root_id)
        parser.feed(body.decode("utf8"))
        parser.close()
        if parser.mounts != 1 or len(parser.pages) != 1:
            message = "Expected exactly one mount and one Page data script."
            raise AssertionError(message)
        page = json.loads(parser.pages[0])
    else:
        message = "Invalid Inertia marker or media type."
        raise AssertionError(message)
    if (
        not isinstance(page, dict)
        or not all(
            isinstance(page.get(k), str) for k in ("component", "url", "version")
        )
        or not isinstance(page.get("props"), dict)
        or not isinstance(page["props"].get("errors"), dict)
        or (component is not None and page["component"] != component)
    ):
        message = "Unexpected page component or invalid page envelope."
        raise AssertionError(message)
    return page


assertPage = assert_page  # noqa: N816 - public fluent test alias
