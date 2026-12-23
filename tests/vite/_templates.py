# ruff: noqa: PT009
# Run this fixture in a fresh interpreter with the standard unittest runner.
"""Verify template rendering inside the isolated provider test application."""

import asyncio
import json
import unittest
from pathlib import Path

from bootstrap.app import app
from orionis.view.contracts.environment import IViewEnvironment

from orionis.vite import IVite, Vite


class TemplateTest(unittest.IsolatedAsyncioTestCase):
    """Exercise the registered Jinja helper across consecutive request scopes."""

    async def testTemplateScopes(self) -> None:
        """
        Render compiled assets using the application's custom paths.

        Returns
        -------
        None
            Check independent scopes, entry selection and escaped URLs.
        """
        await app.boot()
        self.assertTrue(app.bound("orionis.vite"))
        jinja = (await app.make(IViewEnvironment)).getJinjaEnvironment()
        template = jinja.from_string("{{ vite() }}")
        async with app.beginScope():
            empty = jinja.from_string("{{ vite([]) }}")
            self.assertEqual(await empty.render_async(), "")

        path = Path("custom/public/nested/frontend/metadata/assets.json")
        await asyncio.to_thread(path.parent.mkdir, parents=True, exist_ok=True)
        base = "https://cdn.example.test/media&amp;tenant/nested/frontend/"
        previous = None
        for tag in ("first.js", "second.js"):
            await asyncio.to_thread(
                path.write_text,
                json.dumps({"main.js": {"file": tag, "isEntry": True}}),
                encoding="utf-8",
            )
            async with app.beginScope():
                current = await app.make("orionis.vite")
                self.assertIsInstance(current, Vite)
                self.assertIs(current, await app.make(IVite))
                self.assertIsNot(current, previous)
                self.assertEqual(
                    await template.render_async(),
                    f'<script type="module" src="{base}{tag}"></script>',
                )
                previous = current

        image = "resources/images/logo.svg"
        await asyncio.to_thread(
            path.write_text,
            json.dumps(
                {
                    "a.css": {"file": "styles.css", "isEntry": True},
                    "b.js": {"file": "module.js", "isEntry": True},
                    "ignored.js": {"file": "unused.js", "isEntry": True},
                    image: {"file": "assets/logo-ab.svg", "src": image},
                },
            ),
            encoding="utf-8",
        )
        async with app.beginScope():
            selection = jinja.from_string("{{ vite(['a.css', 'b.js', 'a.css']) }}")
            html = await selection.render_async()
            positional = jinja.from_string("{{ vite('a.css', 'b.js') }}")
            variable = jinja.from_string("{{ vite(entries) }}")
            self.assertEqual(html, await positional.render_async())
            self.assertEqual(
                html,
                await variable.render_async(entries=["a.css", "b.js"]),
            )
            self.assertIn(f'<link rel="stylesheet" href="{base}styles.css">', html)
            self.assertIn(
                f'<script type="module" src="{base}module.js"></script>',
                html,
            )
            self.assertEqual(html.count("styles.css"), 1)
            self.assertNotIn("unused.js", html)
            logo = jinja.from_string('<img src="{{ vite.asset(source) }}">')
            self.assertEqual(
                await logo.render_async(source=image),
                f'<img src="{base}assets/logo-ab.svg">',
            )
            refresh = jinja.from_string("{{ vite.react_refresh() }}")
            self.assertEqual(await refresh.render_async(), "")


if __name__ == "__main__":
    unittest.main()
