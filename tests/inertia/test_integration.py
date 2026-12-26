# ruff: noqa: PT009
# Use unittest assertions and exercise internal contracts directly.
"""Exercise mixed page routing and session behavior in isolated applications."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_PAGES = """
import asyncio
from orionis.support.facades import Inertia as InertiaFacade
from orionis.support.facades import Route
from orionis.http import Request, Response
from orionis.inertia import IInertia, Inertia, defer
from orionis.auth.middleware.authenticate import AuthenticateSessionMiddleware
from orionis.auth.contracts.manager import IAuthManager
from orionis.auth.identity.provider import ModelIdentityProvider
from orionis.schemas import Schema

class Input(Schema):
    name: str

async def index(request: Request, inertia: IInertia) -> Response:
    assert inertia is InertiaFacade.scopedInstance()
    return await inertia.render("Reports", {
        "q": request.queryParams.get("q"), "late": defer(lambda: 42),
        "safe":"</ScRiPt>", "url":request.url,
    })

async def submit(payload: Input, inertia: Inertia) -> Response:
    renderer = InertiaFacade.flash("notice", payload.name)
    assert renderer is inertia
    return inertia.redirect("/reports")

async def show(item: int) -> Response:
    InertiaFacade.share({"id": item})
    await asyncio.sleep(0)
    return await InertiaFacade.render("Item")

async def denied(inertia: Inertia) -> Response:
    inertia.share({"private": "private-denial-details"})
    return Response("private-denial-details", status_code=403)

async def collision(inertia: Inertia) -> Response:
    return await inertia.render("Reports", {"i18n.messages": "private-overwrite"})

async def conflict(inertia: Inertia) -> Response:
    inertia.share({"i18n": "private-overwrite"})
    return await inertia.render("Reports")

async def transition(inertia: Inertia) -> Response:
    return (inertia.withErrors({"email":"invalid"},bag="profile")
        .withErrors({"name":"required"},bag="company")
        .flash("notice", "sent").redirect("/reports#form"))

class FixtureIdentity:
    def getAuthIdentifier(self):
        return 7
    def getAuthPassword(self):
        return "test-only-fingerprint"

async def lookup(self, identifier):
    return FixtureIdentity() if str(identifier) == "7" else None

ModelIdentityProvider.retrieveById = lookup

async def private(auth: IAuthManager, inertia: Inertia) -> Response:
    return await inertia.render("Private", {"id": auth.user().getAuthIdentifier()})

async def login(auth: IAuthManager, inertia: Inertia) -> Response:
    await auth.login(FixtureIdentity())
    return inertia.flash("welcome", True).redirect("/restricted")

async def logout(auth: IAuthManager, inertia: Inertia) -> Response:
    await auth.logout()
    return inertia.redirect("/reports")

async def invalidate(request: Request, inertia: Inertia) -> Response:
    response = await inertia.render("Revoke")
    request.state.session.invalidate()
    return response

async def send(inertia: Inertia) -> Response:
    return inertia.flash("notice","private").redirect("/revoke")

Route.get("/restricted",private).middleware(AuthenticateSessionMiddleware)
Route.post("/login",login)
Route.post("/logout",logout).middleware(AuthenticateSessionMiddleware)
Route.post("/transition",transition)
Route.post("/send",send)
Route.get("/revoke",invalidate)
Route.get("/denied",denied)
Route.get("/collision",collision)
Route.get("/conflict",conflict)
Route.get("/reports",index)
Route.post("/reports",submit).pageForm(back="/reports",precognition=True)
Route.get("/reports/{item:int}",show)
"""
_API = """
from orionis.support.facades import Route

async def api() -> dict:
    return {"api":True}

Route.get("/api",api)
"""
_WEB = """
from orionis.support.facades import Route

async def web() -> dict:
    return {"web": True}

Route.get("/web", web)
Route.get("/build/assets/custom.js", web)
"""
_LAYOUT = """<!doctype html><html lang="es">
<head><title>{{ title }}</title>{% block assets %}{% endblock %}</head>
<body><main>{% block content %}{% endblock %}</main></body>
</html>"""
_ROOT_VIEW = """{% extends "layout.html" %}
{% set title = "Reports <Q1> & Q2" %}
{% block assets %}{{ inertia_head }}{% endblock %}
{% block content %}{{ inertia_app }}{% endblock %}"""


class PageIntegrationTests(unittest.TestCase):
    """Boot a real application without configuring any real backend."""

    def testPublicTranslations(self) -> None:
        """Check cached and development page catalogs on both HTTP transports.

        Returns
        -------
        None
            Verify the initial configuration, compiled snapshot and live file edits.
        """
        self._exercise(("translations", "translations"))
        self._exercise(("translations-dev",))

    def testOptionalRootView(self) -> None:
        """Render inherited Jinja markup only on document requests.

        Returns
        -------
        None
            Verify success and error responses through ASGI and RSGI.
        """
        self._exercise(("root-view",))

    def testLocalClientAssets(self) -> None:
        """Exercise development assets over ASGI and RSGI.

        Returns
        -------
        None
            Check cache validation, custom routes and production isolation.
        """
        self._exercise(("assets",))
        self._exercise(("production",))

    def testCustomBuildDirectory(self) -> None:
        """Serve public disk assets through the existing development URLs.

        Returns
        -------
        None
            Check both transports with a private manifest and a custom build folder.
        """
        self._exercise(("assets",), build_directory="frontend")

    def testColdWarmAndDisabled(self) -> None:
        """Verify the same journey on both sides of persistent route snapshots.

        Returns
        -------
        None
            Compare cold, cached and disabled page routing.
        """
        self._exercise(("cold", "warm", "off", "on"))

    def testLocalDiagnosticsRequireTheOriginalSession(self) -> None:
        """Check the DevTools list and detail routes over ASGI and RSGI.

        Returns
        -------
        None
            Verify access isolation for visit lists and details on both transports.
        """
        self._exercise(("devtools",))

    def testMixedRoutesDispatchOnlyPages(self) -> None:
        """Keep API and web requests out of page dispatch on both transports.

        Returns
        -------
        None
            Check that only page routes enter Inertia dispatch.
        """
        self._exercise(("dispatch-asgi", "dispatch-rsgi"))

    def testRollingBackWithPendingTransfer(self) -> None:
        """Keep CSRF and one-use delivery through a version change and a rollback.

        Returns
        -------
        None
            Verify single delivery after both the upgrade and the rollback.
        """
        self._exercise(("stage", "upgrade", "rollback"))

    def _exercise(
        self,
        modes: tuple[str, ...],
        *,
        build_directory: str = "build",
    ) -> None:
        """Run clean interpreters on one disposable project and cache.

        Parameters
        ----------
        modes : tuple[str, ...]
            Worker scenarios to execute in order.
        build_directory : str, optional
            Directory for browser assets relative to the public disk.

        Returns
        -------
        None
            Check each worker's exit status against the shared project state.
        """
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            translated = modes[0].startswith("translations")
            if "cold" in modes or "root-view" in modes or translated:
                config = root / "config"
                config.mkdir()
                template = Path(__file__).resolve().parents[2] / "config" / "inertia.py"
                (config / "inertia.py").write_bytes(template.read_bytes())
                # A matching file alone must not opt the default document into Jinja.
                views = root / "resources/views"
                views.mkdir(parents=True)
                (views / "layout.html").write_text(_LAYOUT, encoding="utf8")
                (views / "app.html").write_text(_ROOT_VIEW, encoding="utf8")
                settings = 'INERTIA_VERSION="b17"\nINERTIA_TRANSFER_TTL=180\n'
                if "root-view" in modes:
                    settings += 'INERTIA_ROOT_VIEW="app"\n'
                if translated:
                    settings += (
                        'APP_LOCALE="es"\nAPP_FALLBACK_LOCALE="en"\n'
                        'INERTIA_TRANSLATIONS=True\nINERTIA_TRANSLATION_GROUPS=list:["ui"]\n'
                        "INERTIA_MAX_PAGE_BYTES=2048\n"
                        'INERTIA_SSR_URL="http://127.0.0.1:13714"\n'
                        'HTTP_CLIENT_ALLOWED_ORIGINS=list:["http://127.0.0.1:13714"]\n'
                    )
                    lang = root / "resources/lang"
                    for locale in ("en", "es", "fr"):
                        (lang / locale).mkdir(parents=True)
                    for name, lines in {
                        "en/ui": {"login": {"title": "Sign in"}, "save": "Save"},
                        "es/ui": {"login": {"title": "Entrar"}, "safe": "</ScRiPt>"},
                        "es": {"ui.login.title": "private-root"},
                        "es/ui.private": {"title": "private-group"},
                        "fr/private": {"title": "private-locale"},
                    }.items():
                        (lang / f"{name}.json").write_text(
                            json.dumps(lines),
                            encoding="utf8",
                        )
                (root / ".env").write_text(settings, encoding="utf8")
            (root / "pages.py").write_text(_PAGES, encoding="utf8")
            (root / "api.py").write_text(_API, encoding="utf8")
            (root / "web.py").write_text(_WEB, encoding="utf8")
            manifest = root / "storage/inertia/client/manifest.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(
                json.dumps(
                    {
                        "resources/js/app.ts": {
                            "file": "assets/app.js",
                            "isEntry": True,
                            "css": ["assets/app.css"],
                            "assets": [
                                "assets/icons/a.png",
                                "assets/font.woff2",
                                "assets/app.js.map",
                                "assets/custom.js",
                            ],
                        },
                    },
                ),
                encoding="utf8",
            )
            assets = root / "storage/app/public" / build_directory / "assets"
            assets.mkdir(parents=True)
            (assets / "icons").mkdir()
            for name in (
                "app.js",
                "app.css",
                "icons/a.png",
                "font.woff2",
                "app.js.map",
                "custom.js",
                "unlisted.js",
            ):
                (assets / name).write_bytes(b"browser")
            for mode in modes:
                result = subprocess.run(  # noqa: S603 - current interpreter and fixed test script
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        "-X",
                        "utf8",
                        str(Path(__file__).with_name("_journey.py").resolve()),
                        mode,
                    ],
                    capture_output=True,
                    cwd=root,
                    check=False,
                    timeout=90,
                    env={
                        k: v
                        for k, v in os.environ.items()
                        if k.upper()
                        in {
                            "PATH",
                            "SYSTEMROOT",
                            "TEMP",
                            "TMP",
                            "USERPROFILE",
                            "LOCALAPPDATA",
                            "SYSTEMDRIVE",
                            "WINDIR",
                            "COMSPEC",
                            "APPDATA",
                            "PATHEXT",
                            "HOME",
                        }
                    }
                    | {"ORIONIS_VITE_BUILD_DIRECTORY": build_directory},
                )
                self.assertEqual(
                    result.returncode,
                    0,
                    (
                        mode,
                        result.stderr.decode(errors="replace")[-2600:],
                        result.stdout[-640:],
                    ),
                )
            self.assertFalse((root / "public").exists())
