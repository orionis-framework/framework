# ruff: noqa: PT009, PT027
# Use unittest assertions and exercise internal contracts directly.
"""Check that page data is inert in the initial Inertia document."""

import json
from html.parser import HTMLParser
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import Mock
from jinja2 import Environment
from orionis.inertia.client.assets import Assets
from orionis.inertia.rendering.document import RenderedPage, render_document
from orionis.inertia.rendering.root import RootView
from orionis.view.contracts.engine import IViewEngine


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
            scripts[1],
            {"type": "application/json", "data-page": "example"},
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


class TestRootView(IsolatedAsyncioTestCase):
    """Exercise the boundary between a trusted view and serialized page data."""

    head = "{{ inertia_head }}"
    app = "{{ inertia_app }}"

    def _view(self, head: str, body: str) -> RootView:
        """Bind an autoescaped in-memory template to the view contract.

        Parameters
        ----------
        head : str
            Template markup in the document head.
        body : str
            Template markup in the document body.

        Returns
        -------
        RootView
            Renderer with a non-default mount identifier.
        """
        template = Environment(autoescape=True).from_string(
            f'<html lang="es"><head>{head}</head><body>{body}</body></html>',
        )
        engine = Mock(spec=IViewEngine)
        engine.render.side_effect = lambda _name, context: template.render(context)
        return RootView(engine, "app", "portal")

    async def testRequireDistinctSlotsInTheirOwnSections(self) -> None:
        """Reject missing, repeated, misplaced and inert insertion points.

        Returns
        -------
        None
            Require exactly one usable slot per section.
        """
        for head, body in (
            ("", self.app),
            (self.head, ""),
            (self.head * 2, self.app),
            (self.head, self.app * 2),
            (self.app, self.head),
            ("", self.head + self.app),
            (self.head + self.app, ""),
            (f'<meta name="test" content="{self.head}">', self.app),
            (self.head, f"<script>{self.app}</script>"),
            (self.head, f"<template><div>{self.app}</div></template>"),
            (self.head, f"<noscript>{self.app}</noscript>"),
            (self.head, f'<main title="{self.app}">{self.app}</main>'),
        ):
            with self.subTest(head=head, body=body):
                view = self._view(head, body)
                with self.assertRaises(ValueError):
                    await view.render()

    async def testReserveMountAndPageScript(self) -> None:
        """Reject manual copies of the configured mount or page data.

        Returns
        -------
        None
            Recognize alternate HTML spellings before inserting the page.
        """
        for extra in (
            "<MAIN ID=portal></MAIN>",
            '<div id="&#112;ortal"></div>',
            '<script DATA-PAGE="portal" type="application/json">{}</script>',
        ):
            with self.subTest(extra=extra):
                view = self._view(self.head, extra + self.app)
                with self.assertRaises(ValueError):
                    await view.render()

    async def testKeepMarkerTextInPageData(self) -> None:
        """Keep marker-like values inert and preserve the original JSON.

        Returns
        -------
        None
            Confirm that only template slots participate in document assembly.
        """
        wrapper = await self._view(
            self.head,
            f"<noscript>Enable JavaScript</noscript><template></template>{self.app}",
        ).render()
        page = {
            "props": {
                "head": "<!--orionis:inertia-head-->",
                "body": "<!--orionis:inertia-app-->",
                "template": self.head + self.app,
            },
        }
        html = render_document(
            json.dumps(page).encode(),
            TestDocument.assets,
            root_id="portal",
            wrapper=wrapper,
            nonce="test123",
        )
        self.assertNotIn(b"<!--orionis:", html)
        parser = _DOM()
        parser.feed(html.decode())
        scripts = [attrs for tag, attrs in parser.elements if tag == "script"]
        self.assertEqual([item["nonce"] for item in scripts], ["test123", "test123"])
        self.assertEqual(scripts[-1]["data-page"], "portal")
        self.assertEqual(json.loads(parser.text[-1]), page)

    async def testPreserveHydratedBodyInCustomView(self) -> None:
        """Place SSR metadata and hydrated content in separate view slots.

        Returns
        -------
        None
            Preserve the renderer's data script and apply the nonce to managed code.
        """
        wrapper = await self._view(self.head, f"<main>{self.app}</main>").render()
        ssr = RenderedPage(
            "<title>Reports</title>",
            '<script type="application/json" data-page="portal">{}</script>'
            '<div id="portal">Reports</div>',
        )
        html = render_document(
            b"{}",
            TestDocument.assets,
            root_id="portal",
            wrapper=wrapper,
            ssr=ssr,
            clean_visit=True,
            nonce="test123",
        )
        head, body = html.split(b"</head>")
        self.assertIn(ssr.head.encode(), head)
        self.assertLess(head.index(b"replaceState"), head.index(b"app.js"))
        self.assertEqual(head.count(b'nonce="test123"'), 2)
        self.assertEqual(body, f"<body><main>{ssr.body}</main></body></html>".encode())
