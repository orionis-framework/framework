# ruff: noqa: PLC0415, PT009
# Preserve native unittest assertions.
# Import optional benchmark dependencies only after the availability check.
"""
Check factory discovery, server assignments and live HTTP responses.

Use local HTTP requests to verify the optional servers when installed.
"""

import unittest
from argparse import Namespace
from contextlib import chdir, closing
from importlib.util import find_spec
from inspect import iscoroutinefunction
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Self
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

from benchmarks.http_compare import run as compare_run
from benchmarks.http_compare.apps.orionis import app as orionis_benchmark

from tests.benchmarks.http_compare.fixtures import successful_runs


class TestApplicationTargets(unittest.TestCase):
    """
    Check how the runner maps application packages to native servers.

    Resolve every factory without loading the optional frameworks.
    """

    def testEachApplicationHasItsOwnPackage(self: Self) -> None:
        """
        Locate each factory package without importing optional server dependencies.

        Returns
        -------
        None
            Check that both Orionis interfaces share the same application folder.
        """
        apps = Path(compare_run.__file__).parent / "apps"
        for framework in compare_run.FRAMEWORKS.values():
            with self.subTest(framework=framework.name):
                name = framework.name.partition("-")[0]
                package, factory = framework.target.split(":")
                self.assertEqual(package, f"benchmarks.http_compare.apps.{name}")
                self.assertEqual(factory, "create_application")
                spec = find_spec(package)
                if spec is None or spec.origin is None:
                    self.fail(f"Missing benchmark package {package}")
                self.assertEqual(Path(spec.origin), apps / name / "__init__.py")
                self.assertTrue((apps / name / "app.py").is_file())

    def testFrameworksUseTheirAssignedServers(self: Self) -> None:
        """
        Verify native servers and matching settings for every framework.

        Returns
        -------
        None
            Check server assignments, launcher modules, and native CLI arguments.
        """
        servers = {
            "orionis-rsgi": "granian",
            "orionis-asgi": "granian",
            "fastapi": "uvicorn",
            "litestar": "uvicorn",
            "starlette": "uvicorn",
        }
        for framework in compare_run.FRAMEWORKS.values():
            with self.subTest(framework=framework.name):
                server = servers[framework.name]
                command = compare_run.server_command(framework, 2, 8000)
                self.assertEqual(framework.server, server)
                server_module = (
                    "benchmarks.http_compare.uvicorn_server"
                    if server == "uvicorn"
                    else server
                )
                native_options = (
                    [
                        "--interface",
                        framework.interface,
                        "--http",
                        "1",
                        "--runtime-threads",
                        "1",
                        "--task-impl",
                        "asyncio",
                        "--http1-keep-alive",
                        "--no-ws",
                        "--no-reload",
                        "--no-respawn-failed-workers",
                        "--no-metrics",
                    ]
                    if server == "granian"
                    else [
                        "--http",
                        "h11",
                        "--ws",
                        "none",
                        "--lifespan",
                        "on",
                        "--no-use-colors",
                    ]
                )
                self.assertEqual(
                    command,
                    [
                        compare_run.sys.executable,
                        "-B",
                        "-m",
                        server_module,
                        framework.target,
                        "--factory",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        "8000",
                        "--workers",
                        "2",
                        "--loop",
                        "asyncio",
                        "--no-access-log",
                        "--log-level",
                        "info",
                        *native_options,
                    ],
                )


class TestOrionisApplication(unittest.TestCase):
    """
    Verify the Orionis factory contains only native app configuration.

    Replace the application builder to inspect its configuration in isolation.
    """

    def testFactoryUsesStagedRoutesWithoutTracking(self: Self) -> None:
        """
        Verify native app creation uses staged routes without startup hooks.

        Returns
        -------
        None
            Check app configuration and the absence of copied files or callbacks.
        """
        app = Mock()
        app.withRouting.return_value = app
        app.withConfigApp.return_value = app
        app.create.return_value = app
        with (
            TemporaryDirectory() as temporary,
            chdir(temporary),
            patch.object(
                orionis_benchmark,
                "Application",
                return_value=app,
            ) as application,
        ):
            result = orionis_benchmark.create_application()
            directory = Path.cwd()
            self.assertTrue(directory.samefile(temporary))
            self.assertEqual(list(directory.iterdir()), [])
            application.assert_called_once_with(base_path=directory)
            app.withRouting.assert_called_once_with(api="_http_compare_routes.py")
            app.withConfigApp.assert_called_once_with(
                env="production",
                debug=False,
                maintenance=False,
            )
            app.on.assert_not_called()
            app.create.assert_called_once_with()
            self.assertIs(result, app)


@unittest.skipUnless(
    all(
        find_spec(name) is not None
        for name in ("fastapi", "litestar", "starlette", "uvicorn")
    ),
    "Install the benchmark dependency group to test the real applications",
)
class TestMinimalApplications(unittest.TestCase):
    """
    Verify the five native servers without publishing performance results.

    Run the real factories on loopback and replace the load generator.
    """

    def testNativeAsgiRoutersHaveOnlyTheRootRoute(self: Self) -> None:
        """
        Verify native ASGI routers register only the measured root route.

        Returns
        -------
        None
            Check async handlers and the absence of auxiliary routes.
        """
        from benchmarks.http_compare.apps import fastapi, litestar, starlette

        for module in (fastapi, litestar, starlette):
            with self.subTest(framework=module.__name__):
                self.assertTrue(iscoroutinefunction(module.hello))
                app = module.create_application()
                self.assertEqual([route.path for route in app.routes], ["/"])

    def testNativeAppsServeOnlyHelloWorld(self: Self) -> None:
        """
        Verify payload, keep-alive, route isolation, and native server cleanup.

        Returns
        -------
        None
            Check real responses, framework preparation, and server termination.
        """
        sample = successful_runs()[0]

        def load(
            _oha: Path,
            url: str,
            _seconds: float,
            _connections: int,
            _output: Path,
            _commands: list[dict[str, Any]],
        ) -> dict[str, int | float]:
            """
            Send correctness requests instead of generating benchmark load.

            Parameters
            ----------
            _oha : Path
                Load-generator path, unused by this double.
            url : str
                Root URL of the running benchmark application.
            _seconds : float
                Requested duration, unused by this double.
            _connections : int
                Requested concurrency, unused by this double.
            _output : Path
                Measurement output path, unused by this double.
            _commands : list[dict[str, Any]]
                Command log, unused by this double.

            Returns
            -------
            dict[str, int | float]
                Successful fixture sample after validating HTTP responses.
            """
            with closing(
                compare_run.http.client.HTTPConnection(
                    urlsplit(url).netloc,
                    timeout=5,
                ),
            ) as connection:
                for _ in range(2):
                    connection.request("GET", "/")
                    response = connection.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.read(), b"Hello World")
                    self.assertEqual(
                        response.getheader("content-type", "").split(";", 1)[0],
                        "text/plain",
                    )
                    self.assertEqual(response.version, 11)
                    self.assertFalse(response.will_close)
                for path in ("/_benchmark/worker", "/docs", "/openapi.json"):
                    connection.request("GET", path)
                    response = connection.getresponse()
                    self.assertEqual(response.status, 404, path)
                    response.read()
            return sample

        args = Namespace(warmup=0.1, duration=0.1, connections=1, repetitions=1)
        cases = [
            (framework, workers)
            for framework in compare_run.FRAMEWORKS.values()
            for workers in (1, 2)
            if workers == 1
            or (framework.server == "uvicorn" and compare_run.sys.platform != "win32")
        ]
        for framework, workers in cases:
            with (
                self.subTest(framework=framework.name, workers=workers),
                TemporaryDirectory() as temporary,
            ):
                output = Path(temporary)
                (output / "logs").mkdir()
                (output / "raw").mkdir()
                row = {"status": "pending"}
                with (
                    patch.object(compare_run, "run_load", side_effect=load) as generate,
                    patch.object(
                        compare_run,
                        "stop_server",
                        wraps=compare_run.stop_server,
                    ) as stop,
                ):
                    compare_run.benchmark_case(
                        framework,
                        workers,
                        args,
                        output / "unused-oha",
                        output,
                        [],
                        row,
                    )
                self.assertEqual(row["status"], "ok")
                warmup = framework.name in {"orionis-asgi", "orionis-rsgi"}
                self.assertEqual("warmup" in row, warmup)
                self.assertEqual(generate.call_count, 1 + warmup)
                self.assertIsNotNone(stop.call_args.args[0].poll())
