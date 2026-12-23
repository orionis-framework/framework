# ruff: noqa: PT009, S603
# Exercise real startup in a fresh interpreter without changing runner globals.
"""
Test HTTP access from ASGI and Reactor.

Each probe boots an isolated application with a named integration.
"""

import asyncio
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Never

import httpx
from orionis.foundation.application import Application
from orionis.http import JSONResponse
from orionis.http.base import BaseController
from orionis.http.client.contracts.manager import IHttpManager
from orionis.http.client import manager as manager_module
from orionis.support.facades import Http
from orionis.test import TestCase
from tests.fixtures.subprocess_environment import checkout_environment
from tests.http.test_support import replace_attribute

_ORIGIN = "https://crm.example.com"
_CONTACT = {"id": 42, "name": "Ana"}


class ContactsController(BaseController):
    """
    Use the public facade inside a method reached through the ASGI dispatcher.

    The test router invokes this action from a real ASGI request.
    """

    async def index(self) -> JSONResponse:
        """
        Return CRM contacts as a server-side JSON response.

        Returns
        -------
        JSONResponse
            Response returned to the incoming ASGI request.
        """
        result = await (
            Http.client("crm")
            .acceptJson()
            .withToken("fixture-token")
            .timeout(5)
            .connectTimeout(2)
            .deadline(8)
            .get("/contacts")
        )
        return JSONResponse(result.throw().json("data", default=[]))


class CreateContactCommand:
    """
    Use the contract injected into a real command handler.

    Reactor resolves the manager when it invokes the handler.
    """

    async def execute(self, http: IHttpManager) -> int:
        """
        Create the example contact using the application-managed HTTP client.

        Parameters
        ----------
        http : IHttpManager
            HTTP manager supplied by dependency injection.

        Returns
        -------
        int
            Command exit code.
        """
        result = await http.client("crm").post("/contacts", json=_CONTACT)
        return 0 if result.throw().status() == 201 else 1  # noqa: PLR2004


def _application(base: Path) -> Application:
    """
    Write application routes and register the trusted CRM integration.

    Parameters
    ----------
    base : Path
        Temporary root directory for the test application.

    Returns
    -------
    Application
        Isolated framework application.
    """
    routes = base / "outbound_routes"
    routes.mkdir()
    (routes / "__init__.py").touch()
    module = "tests.http.client.test_entrypoints"
    (routes / "api.py").write_text(
        "from orionis.support.facades import Route\n"
        f"from {module} import ContactsController\n"
        'Route.get("/contacts", [ContactsController, "index"])\n',
        encoding="utf-8",
    )
    (routes / "console.py").write_text(
        "from orionis.support.facades import Reactor\n"
        f"from {module} import CreateContactCommand\n"
        'Reactor.command("crm:create", [CreateContactCommand, "execute"])\n',
        encoding="utf-8",
    )
    app = Application(base_path=base)
    app.withConfigHttpClient(
        allowed_origins=[_ORIGIN],
        clients={"crm": {"base_url": _ORIGIN}},
    )
    app.withRouting(api="outbound_routes/api.py", console="outbound_routes/console.py")
    return app.create()


async def _probe(mode: str, root: Path) -> None:
    """Exercise both real dispatchers from cold, application-local registrations.

    Parameters
    ----------
    mode : str
        Entry point selected for the subprocess probe.
    root : Path
        Root directory of the isolated test application.

    Returns
    -------
    None
        Record the result in ``attempts``.
    """
    sys.path.insert(0, str(root))
    app = _application(root)
    http = await app.make(IHttpManager)
    url = _ORIGIN + "/contacts"
    cases = TestCase()
    fixture = {
        ("GET", url): http.response({"data": [_CONTACT]}),
        ("POST", url): http.response(_CONTACT, status=201),
    }
    attempts = []

    async def forbid_transport(_config: object) -> Never:
        """
        Refuse and record every attempt to initialize an outbound connection pool.

        Parameters
        ----------
        _config : object
            Configuration passed to the guarded transport factory.

        Returns
        -------
        Never
            Every recorded attempt to open an outbound socket raises an assertion.
        """
        attempts.append(1)
        message = "An outbound socket was requested."
        raise AssertionError(message)

    try:
        with replace_attribute(manager_module, "create_transport", forbid_transport):
            async with http.fake(fixture) as fake:
                if mode in {"asgi", "direct"}:
                    result = await (_asgi(app) if mode == "asgi" else _request(app))
                    cases.assertEqual(result.status_code, 200, result.text)
                    cases.assertEqual(result.json(), [_CONTACT])
                    fake.assertSent(
                        lambda req: (
                            req.method == "GET"
                            and req.url == url
                            and ("Authorization", "Bearer fixture-token") in req.headers
                        ),
                    )
                else:
                    cases.assertEqual(await app.handleCommand(["crm:create"]), 0)
                    fake.assertSent(
                        lambda req: (
                            req.method == "POST"
                            and req.url == url
                            and json.loads(req.body) == _CONTACT
                        ),
                    )
                fake.assertSentCount(1)
            cases.assertEqual(attempts, [])
    finally:
        await app.aclose()


async def _request(app: Application) -> httpx.Response:
    """
    Dispatch the incoming request directly to the ASGI application.

    Parameters
    ----------
    app : Application
        Application that owns configuration and runtime state.

    Returns
    -------
    httpx.Response
        Wire response supplied by the test transport.
    """
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://local.test",
    ) as incoming:
        return await incoming.get("/contacts")


async def _asgi(app: Application) -> httpx.Response:
    """
    Run ASGI lifespan and HTTP dispatch as sibling tasks on the same loop.

    Parameters
    ----------
    app : Application
        Application that owns configuration and runtime state.

    Returns
    -------
    httpx.Response
        Wire response supplied by the test transport.
    """
    events = asyncio.Queue()
    acknowledgements = asyncio.Queue()
    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(app({"type": "lifespan"}, events.get, acknowledgements.put))
        await events.put({"type": "lifespan.startup"})
        started = await acknowledgements.get()
        TestCase().assertEqual(started["type"], "lifespan.startup.complete", started)
        try:
            result = await _request(app)
        finally:
            await events.put({"type": "lifespan.shutdown"})
            stopped = await acknowledgements.get()
            TestCase().assertEqual(
                stopped["type"],
                "lifespan.shutdown.complete",
                stopped,
            )
    return result


class TestOutboundEntrypoints(TestCase):
    """
    Isolate pinned facades and provider startup from the surrounding suite.

    Each entry point runs in a fresh Python interpreter.
    """

    def _run(self, mode: str) -> None:
        """Propagate a failed child probe with its startup diagnostics.

        Parameters
        ----------
        mode : str
            Entry point selected for the subprocess probe.

        Returns
        -------
        None
            No return value.
        """
        with TemporaryDirectory() as directory:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "tests.http.client.test_entrypoints",
                    mode,
                ],
                cwd=directory,
                capture_output=True,
                timeout=45,
                check=False,
                encoding="utf-8",
                env={**checkout_environment(), "PYTHONIOENCODING": "utf-8"},
            )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def testAsgiControllerFluentFacade(self) -> None:
        """
        Attach and dispatch an ordinary API route through the real application.

        Returns
        -------
        None
            No return value.
        """
        self._run("asgi")

    def testDirectAsgiControllerFluentFacade(self) -> None:
        """
        Dispatch the same application route without a server lifespan channel.

        Returns
        -------
        None
            No return value.
        """
        self._run("direct")

    def testReactorCommandInjectedManager(self) -> None:
        """
        Load console routes and dispatch the named command through its kernel.

        Returns
        -------
        None
            No return value.
        """
        self._run("cli")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(_probe(sys.argv[1], Path(directory)))
