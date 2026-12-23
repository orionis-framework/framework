# ruff: noqa: PT009, PT027, SLF001
# Use Orionis TestCase assertions and observe private bootstrap and lifecycle state.
"""
Test outbound HTTP registration, configuration and upgrades.

The cases cover both first startup and cached configuration.
"""

import ast
import inspect
import os
import sys
from dataclasses import asdict, fields, is_dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Never

from config.http_client import BootstrapHttpClient
from orionis.container.context.scope import ScopedContext
from orionis.environment.core.dot_env import DotEnv
from orionis.foundation.application import Application
from orionis.foundation.config.http_client import HttpClientConfig, HttpClientProfile
from orionis.foundation.config.startup import Configuration
from orionis.foundation.core_config import get_core_config_mapping
from orionis.http.client.contracts import IHttpManager
from orionis.http.client import manager as manager_module
from orionis.http.client.exceptions import HttpConfigurationException
from orionis.http.client.manager import HttpManager
from orionis.http.client.pending import PendingRequest
from orionis.support.facades import Http
from orionis.support.facades import http as http_facade
from orionis.support.patterns.singleton.meta import _MISSING
from orionis.test import TestCase
from tests.http.test_support import replace_attribute

if TYPE_CHECKING:
    from types import ModuleType

_ORIGIN = "https://crm.example.com"
_PROVIDER = "orionis.http.client.provider.HttpClientProvider"


def isolated_app(root: Path) -> Application:
    """
    Build an independent application without replacing the test runner.

    Parameters
    ----------
    root : Path
        Root directory of the isolated test application.

    Returns
    -------
    Application
        Isolated framework application.
    """
    app = object.__new__(Application)
    Application.__init__(app, base_path=root)
    return app


class TestOutboundBootstrap(TestCase):
    """
    Test how the application registers the HTTP client.

    Each case starts with its own configuration or compiled snapshot.
    """

    def _loadPolicyEnvironment(self, content: str) -> None:
        """
        Load a temporary dotenv file independently of the test runner.

        Parameters
        ----------
        content : str
            File contents to expose through the framework environment facade.

        Returns
        -------
        None
            Restore the singleton and process environment during test cleanup.
        """
        directory = self.enterContext(TemporaryDirectory())
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("HTTP_CLIENT_") and key != "PYTHON_DOTENV_DISABLED"
        }
        self.enterContext(replace_attribute(os, "environ", environment))
        self.enterContext(replace_attribute(DotEnv, "_singleton_instance", _MISSING))
        path = Path(directory) / ".env"
        path.write_text(content, encoding="utf-8")
        DotEnv(str(path))

    def testMissingEnvironmentUsesTheShippedHttpClientPolicy(self) -> None:
        """
        Preserve the default outbound policy in applications without overrides.

        Returns
        -------
        None
            Verify all defaults in the core entity and the application template.
        """
        self._loadPolicyEnvironment("")
        expected = {
            "allowed_origins": (),
            "clients": {},
            "connect_timeout": 5.0,
            "read_timeout": 5.0,
            "write_timeout": 5.0,
            "pool_timeout": 2.0,
            "deadline": 15.0,
            "keepalive_expiry": 5.0,
            "max_request_bytes": 1_048_576,
            "max_response_bytes": 4_194_304,
            "max_connections": 32,
            "max_keepalive_connections": 16,
            "max_in_flight": 32,
            "max_pending": 64,
        }
        for policy in (HttpClientConfig, BootstrapHttpClient):
            with self.subTest(policy=policy.__name__):
                self.assertEqual(asdict(policy()), expected)

    def testDotenvConfiguresBothHttpClientPolicies(self) -> None:
        """
        Read named clients, fractional timeouts and pool limits from a dotenv file.

        Returns
        -------
        None
            Confirm each policy reads the same settings and honors explicit inputs.
        """
        clients = {"crm": {"base_url": _ORIGIN, "read_timeout": 0.75}}
        limits = {
            "connect_timeout": 1.5,
            "read_timeout": 2.5,
            "write_timeout": 3.5,
            "pool_timeout": 0.25,
            "deadline": 8.5,
            "keepalive_expiry": 6.5,
            "max_request_bytes": 1024,
            "max_response_bytes": 2048,
            "max_connections": 7,
            "max_keepalive_connections": 0,
            "max_in_flight": 3,
            "max_pending": 0,
        }
        values = {
            "allowed_origins": f'"list:{[_ORIGIN]!r}"',
            "clients": f'"dict:{clients!r}"',
            **limits,
        }
        self._loadPolicyEnvironment(
            "\n".join(
                f"HTTP_CLIENT_{name.upper()}={value}" for name, value in values.items()
            ),
        )
        expected = {"allowed_origins": (_ORIGIN,), "clients": clients, **limits}
        self.assertEqual(get_core_config_mapping()["http_client"], expected)
        for policy in (HttpClientConfig, BootstrapHttpClient):
            with self.subTest(policy=policy.__name__):
                self.assertEqual(asdict(policy()), expected)
                explicit = policy(deadline=4.0, allowed_origins=[], clients={})
                self.assertEqual(explicit.deadline, 4.0)
                self.assertEqual(explicit.allowed_origins, ())
                self.assertEqual(explicit.clients, {})
                self.assertEqual(explicit.read_timeout, limits["read_timeout"])

    def testDiscoveredProfileOverridesProgrammaticSectionBeforeCompilation(
        self,
    ) -> None:
        """
        Discover application policy after programmatic overrides on a cold boot.

        Returns
        -------
        None
            No return value.
        """
        source = """from dataclasses import dataclass, field
from orionis.foundation.config.http_client import HttpClientConfig, HttpClientProfile

@dataclass(frozen=True, kw_only=True)
class LocalHttp(HttpClientConfig):
    allowed_origins: tuple[str, ...] = ("https://crm.example.com",)
    clients: dict[str, HttpClientProfile] = field(default_factory=lambda: {
        "crm": HttpClientProfile(base_url="https://crm.example.com", deadline=4),
    })
"""
        with ScopedContext.setCurrentScope(None), TemporaryDirectory() as directory:
            base = Path(directory)
            package = base / "outbound_config_fixture"
            package.mkdir()
            (package / "__init__.py").touch()
            (package / "http_client.py").write_text(source, encoding="utf-8")
            with replace_attribute(sys, "path", [str(base), *sys.path]):
                try:
                    app = isolated_app(base)
                    cache_path = str(base / "bootstrap-cache")
                    app.compile(path=cache_path)
                    app.withConfigPaths(config=package.name)
                    app.withConfigHttpClient(
                        allowed_origins=["https://old.example.org"],
                        clients={"old": {"base_url": "https://old.example.org"}},
                    )
                    app.create()
                    self.assertEqual(
                        app.config("http_client.allowed_origins"),
                        [_ORIGIN],
                    )
                    expected = {"crm": {"base_url": _ORIGIN, "deadline": 4}}
                    self.assertEqual(app.config("http_client.clients"), expected)
                    warm = isolated_app(base)
                    warm.compile(path=cache_path)
                    self.assertTrue(warm._Application__is_compiled)
                    warm.create()
                    self.assertEqual(warm.config("http_client.clients"), expected)
                finally:
                    sys.modules.pop(package.name + ".http_client", None)
                    sys.modules.pop(package.name, None)

    def testDefaultsAndProfilesSurviveConfigurationDiscovery(self) -> None:
        """
        Round-trip the entity and retain only independent normalized values.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(BootstrapHttpClient().toDict(), HttpClientConfig().toDict())
        self.assertEqual(Configuration().http_client, HttpClientConfig())
        self.assertEqual(
            get_core_config_mapping()["http_client"],
            asdict(HttpClientConfig()),
        )
        mutable = {
            "crm": {
                "base_url": "https://CRM.example.com:443",
                "headers": {"Accept": "text/plain"},
            },
        }
        config = HttpClientConfig(
            allowed_origins=[_ORIGIN],
            clients=mutable,
            max_pending=0,
        )
        mutable["crm"]["headers"]["Accept"] = "changed"
        self.assertEqual(config.allowed_origins, (_ORIGIN,))
        self.assertEqual(config.clients["crm"]["headers"], {"Accept": "text/plain"})
        self.assertEqual(config.clients["crm"]["base_url"], _ORIGIN)
        self.assertEqual(HttpClientConfig(**asdict(config)), config)

    def testTypedProfilesRoundTripAlongsideDictionaryProfiles(self) -> None:
        """
        Normalize both profile formats into independent serializable settings.

        Returns
        -------
        None
            Verify explicit overrides and inheritance across both config entities.
        """
        self.assertTrue(is_dataclass(HttpClientProfile))
        self.assertRaises(TypeError, HttpClientProfile)
        limits = {
            "connect_timeout": 1.25,
            "read_timeout": 1.5,
            "write_timeout": 2.5,
            "pool_timeout": 0.5,
            "deadline": 4.0,
            "max_request_bytes": 256,
            "max_response_bytes": 512,
        }
        expected = {
            "typed": {
                "base_url": _ORIGIN,
                "headers": {"Accept": "text/plain"},
                **limits,
            },
            "inherited": {"base_url": _ORIGIN},
            "legacy": {"base_url": _ORIGIN, "deadline": 3},
        }
        for policy in (HttpClientConfig, BootstrapHttpClient):
            with self.subTest(policy=policy.__name__):
                headers = {"Accept": "text/plain"}
                clients = {
                    "typed": HttpClientProfile(
                        base_url="https://CRM.example.com:443",
                        headers=headers,
                        **limits,
                    ),
                    "inherited": HttpClientProfile(base_url=_ORIGIN, deadline=None),
                    "legacy": {"base_url": _ORIGIN, "deadline": 3},
                }
                config = policy(allowed_origins=[_ORIGIN], clients=clients)
                headers["Accept"] = "changed"
                self.assertEqual(config.toDict()["clients"], expected)
                self.assertEqual(asdict(config)["clients"], expected)
                self.assertEqual(policy(**config.toDict()), config)

    def testTypedProfilesEnforceGlobalPolicy(self) -> None:
        """
        Apply the existing destination, header and limit rules to typed profiles.

        Returns
        -------
        None
            Verify policy failures retain their public exception type.
        """
        for values in (
            *({item.name: object()} for item in fields(HttpClientProfile)),
            {"base_url": None},
            {"base_url": "https://other.example.com"},
            {"headers": {"Authorization": "SECRET_EXAMPLE"}},
            {"connect_timeout": 6},
            {"max_response_bytes": 0},
        ):
            with self.subTest(fields=tuple(values)):
                with self.assertRaises(HttpConfigurationException) as error:
                    profile = HttpClientProfile(**{"base_url": _ORIGIN, **values})
                    HttpClientConfig(
                        allowed_origins=[_ORIGIN],
                        clients={"crm": profile},
                    )
                self.assertNotIn("SECRET_EXAMPLE", str(error.exception))

    def testHttpOriginsAndProfilePathsSurviveConfigurationDiscovery(self) -> None:
        """Normalize default ports and preserve the service path of a named client.

        Returns
        -------
        None
            No return value.
        """
        for policy in (HttpClientConfig, BootstrapHttpClient):
            with self.subTest(policy=policy.__name__):
                service = "http://192.0.2.10/swm-api-net2"
                config = policy(
                    allowed_origins=[
                        service,
                        "192.0.2.10:80",
                        "http://192.0.2.10:443",
                        "[::1]:8080",
                        "HTTP://API.example:80",
                    ],
                    clients={"service": HttpClientProfile(base_url=service)},
                )
                self.assertEqual(
                    config.allowed_origins,
                    (
                        "http://192.0.2.10",
                        "http://192.0.2.10:443",
                        "http://[::1]:8080",
                        "http://api.example",
                    ),
                )
                self.assertEqual(config.clients["service"]["base_url"], service)
                self.assertEqual(policy(**config.toDict()), config)

    def testInvalidPoliciesAreRejectedWithoutSensitiveDiagnostics(self) -> None:
        """
        Check numeric bounds, profile ceilings, reserved headers and destinations.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpConfigurationException``.
        """
        for values in (
            {"unsupported": True},
            {"allowed_origins": _ORIGIN},
            {"allowed_origins": ["ftp://crm.example.com"]},
            {"allowed_origins": ["crm.example.com:8080"]},
            {"allowed_origins": ["http://crm.example.com/api?version=1"]},
            {"allowed_origins": ["http://crm.example.com/api#section"]},
            {"connect_timeout": True},
            {"deadline": float("nan")},
            {"read_timeout": float("inf")},
            {"max_request_bytes": False},
            {"max_response_bytes": 0},
            {"max_pending": -1},
            {"keepalive_expiry": 0},
            {"max_keepalive_connections": 33},
            {"max_connections": 0},
            {"clients": {"crm": {"base_url": "https://other.example.com"}}},
            {"clients": {"crm": {"base_url": _ORIGIN + "/api?version=1"}}},
            *(
                {"clients": {"crm": {"base_url": _ORIGIN, **profile}}}
                for profile in (
                    {"headers": {"Authorization": "SECRET_EXAMPLE"}},
                    {"max_in_flight": 1},
                    {"deadline": 16},
                    {"deadline": None},
                    {"read_timeout": -2},
                    {"max_request_bytes": 2_000_000},
                    {"max_response_bytes": False},
                )
            ),
        ):
            with self.subTest(fields=tuple(values)):
                policy = {"allowed_origins": [_ORIGIN], **values}
                with self.assertRaises(HttpConfigurationException) as error:
                    HttpClientConfig(**policy)
                self.assertNotIn("SECRET_EXAMPLE", str(error.exception))

    async def testEagerFacadeUsesInjectedSingletonWithoutRealTransport(self) -> None:
        """
        Boot a profile, construct its first chain and run a fake request.

        Returns
        -------
        None
            Verify explicit preloading without opening an HTTP connection.
        """
        original_load = manager_module.load_stack
        loads = 0

        def observe_load() -> ModuleType:
            """Count each request to load the HTTP stack.

            Returns
            -------
            ModuleType
                Real HTTP module returned by the transport loader.
            """
            nonlocal loads
            loads += 1
            return original_load()

        def unexpected_transport(_config: HttpClientConfig) -> Never:
            """
            Fail immediately if bootstrap or a fake opens a real transport.

            Parameters
            ----------
            _config : HttpClientConfig
                Configuration passed to the guarded transport factory.

            Returns
            -------
            Never
                Any attempt to open a real transport fails the fake-only test.
            """
            self.fail("A fake-only integration must not open a network transport.")

        with ScopedContext.setCurrentScope(None), TemporaryDirectory() as directory:
            app = isolated_app(Path(directory))
            profile = HttpClientProfile(
                base_url=_ORIGIN,
                headers={"X-Client": "crm"},
                connect_timeout=1.5,
            )
            app.withConfigHttpClient(
                allowed_origins=[_ORIGIN],
                clients={"crm": profile},
            )
            # Isolated application objects need their own facade resolution target.
            with (
                replace_attribute(Http, "_application", app),
                replace_attribute(Http, "_pinned_instance", None),
                replace_attribute(manager_module, "load_stack", observe_load),
                replace_attribute(
                    manager_module,
                    "create_transport",
                    unexpected_transport,
                ),
            ):
                app.create()
                self.assertIn(
                    _PROVIDER,
                    app._Application__bootstrap["providers"]["eager"],
                )
                manager = await app.make(IHttpManager)
                self.assertIsInstance(manager, HttpManager)
                await app.boot()
                try:
                    self.assertEqual(loads, 0)
                    await manager.preload()
                    self.assertEqual(loads, 1)
                    self.assertIn("httpx", sys.modules)
                    self.assertIn("httpcore", sys.modules)
                    self.assertIs(await Http.resolve(), manager)
                    first = Http.client("crm").acceptJson()
                    self.assertIsInstance(first, PendingRequest)
                    with self.assertRaises(HttpConfigurationException):
                        Http.client("missing")
                    async with Http.fake(
                        {
                            ("GET", _ORIGIN + "/ok"): Http.response({"ok": True}),
                            ("QUERY", _ORIGIN + "/ok"): Http.response({"found": True}),
                        },
                    ) as fake:
                        self.assertTrue((await first.get("/ok")).json("ok"))
                        fake.assertSent(
                            lambda request: (
                                ("X-Client", "crm") in request.headers
                                and request.timeouts[0] == profile.connect_timeout
                            ),
                        )
                        result = await Http.query(_ORIGIN + "/ok", json={"id": 42})
                        self.assertTrue(result.json("found"))
                finally:
                    await app.aclose()

    def testPreviousCompiledSnapshotsRebuildAndWarmStart(self) -> None:
        """
        Invalidate pre-client snapshots before they can lock application overrides.

        Returns
        -------
        None
            No return value.
        """
        for removed in ("config", "provider"):
            with (
                self.subTest(removed=removed),
                ScopedContext.setCurrentScope(None),
                TemporaryDirectory() as directory,
            ):
                base = Path(directory)
                cache_path = str(base / "bootstrap-cache")
                first = isolated_app(base)
                first.compile(path=cache_path)
                first.create()
                store = first._Application__compiled_state_store
                previous = store.get()
                if removed == "config":
                    previous["config"].pop("http_client")
                else:
                    previous["providers"]["eager"].pop(_PROVIDER)
                store.save(previous)

                updated = isolated_app(base)
                updated.compile(path=cache_path)
                updated.withConfigHttpClient(allowed_origins=[_ORIGIN])
                updated.create()
                self.assertEqual(
                    updated.config("http_client.allowed_origins"),
                    [_ORIGIN],
                )
                self.assertIn(
                    _PROVIDER,
                    updated._Application__bootstrap["providers"]["eager"],
                )
                warm = isolated_app(base)
                warm.compile(path=cache_path)
                self.assertTrue(warm._Application__is_compiled)
                warm.withConfigHttpClient(allowed_origins=[])
                warm.create()
                self.assertEqual(warm.config("http_client.allowed_origins"), [_ORIGIN])
                self.assertEqual(warm.config("http"), updated.config("http"))

    def testFluentAndAsyncFacadeSignaturesMatchTheManager(self) -> None:
        """
        Check the typed facade's synchronous and asynchronous public methods.

        Returns
        -------
        None
            No return value.
        """
        stub = Path(http_facade.__file__).with_suffix(".pyi")
        declaration = next(
            node
            for node in ast.parse(stub.read_text(encoding="utf-8")).body
            if isinstance(node, ast.ClassDef)
        )
        self.assertIsNotNone(ast.get_docstring(declaration))
        methods = [
            member
            for member in declaration.body
            if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        self.assertTrue(methods)
        for method in methods:
            with self.subTest(method=method.name):
                target = getattr(
                    Http
                    if method.name in {"resolve", "getFacadeAccessor"}
                    else HttpManager,
                    method.name,
                )
                self.assertEqual(
                    isinstance(method, ast.AsyncFunctionDef),
                    inspect.iscoroutinefunction(target),
                )
                declared = [
                    arg.arg for arg in (*method.args.args[1:], *method.args.kwonlyargs)
                ]
                if method.args.vararg:
                    declared.append(method.args.vararg.arg)
                if method.args.kwarg:
                    declared.append(method.args.kwarg.arg)
                params = list(inspect.signature(target).parameters)
                self.assertEqual(
                    declared,
                    [param for param in params if param != "self"],
                )
