# ruff: noqa: PT009, PT027
# Use unittest assertions and exercise internal contracts directly.
"""Check that page data is inert in the initial Inertia document."""

import json
from html.parser import HTMLParser
from unittest import TestCase
from orionis.inertia.assets import Assets
from orionis.inertia.document import RenderedPage, render_document


class _DOM(HTMLParser):
    """Collect real scripts and root elements in a standard HTML parser."""

    def __init__(self) -> None:
        """Initialize the element and text collectors.

        Returns
        -------
        None
            Create separate lists for opening elements and raw text.
        """
        super().__init__()
        self.elements = []
        self.text = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        """Collect each opening element.

        Parameters
        ----------
        tag : str
            Opening tag name.
        attrs : list
            Attribute pairs supplied by the HTML parser.

        Returns
        -------
        None
            Append the tag and its attribute mapping to the element list.
        """
        self.elements.append((tag, dict(attrs)))

    def handle_data(self, data: str) -> None:
        """Collect script data.

        Parameters
        ----------
        data : str
            Raw text fragment emitted by the HTML parser.

        Returns
        -------
        None
            Append the current text segment to the script collector.
        """
        self.text.append(data)


class TestDocument(TestCase):
    """Verify page identity, hydration and URL cleanup."""

    assets = Assets("release", '<script type="module" src="/app.js"></script>')

    def testInertScript(self) -> None:
        """Protect the raw-text context and round-trip Unicode without entities.

        Returns
        -------
        None
            Check script boundaries and decode the original Unicode content.
        """
        page = {"value": '</ScRiPt><script>alert(1)</script>"&\u2028\u2029'}
        payload = json.dumps(page, ensure_ascii=False).encode()
        html = render_document(payload, self.assets, root_id="example")
        parser = _DOM()
        parser.feed(html.decode())
        scripts = [entry for name, entry in parser.elements if name == "script"]
        self.assertEqual(len(scripts), 2)
        self.assertEqual(
            scripts[1], {"type": "application/json", "data-page": "example"},
        )
        self.assertEqual(json.loads(parser.text[-1]), page)
        self.assertIn(("div", {"id": "example"}), parser.elements)

    def testNoDuplicateSSRMarkup(self) -> None:
        """Pass through one private renderer body and head.

        Returns
        -------
        None
            Count the renderer's root and head elements in the final document.
        """
        initial = RenderedPage("<title>First</title>", '<div id="app">First</div>')
        html = render_document(b"{}", self.assets, ssr=initial)
        self.assertEqual(html.count(b'id="app"'), 1)
        self.assertEqual(html.count(b"<title>"), 1)

    def testCleanupBeforeModules(self) -> None:
        """Clean transfer URLs first and propagate the CSP nonce.

        Returns
        -------
        None
            Check cleanup order and the nonce applied to script tags.
        """
        html = render_document(b"{}", self.assets, clean_visit=True, nonce="abc")
        self.assertLess(html.index(b"replaceState"), html.index(b"app.js"))
        self.assertEqual(html.count(b'nonce="abc"'), 3)
        with self.assertRaises(ValueError):
            render_document(b"{}", self.assets, root_id='" onload="x')
        with self.assertRaises(ValueError):
            render_document(b"{}", self.assets, nonce='" onload="x')
