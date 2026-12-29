# ruff: noqa: FBT003, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep established public and external protocol names and signatures.
"""Exercise application configuration."""

from __future__ import annotations
import locale
import os
import tempfile
import time
import pendulum
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch
import orionis.foundation.application as application_module
from orionis.cache.file_based_cache import FileBasedCache
from orionis.container.context.scope import ScopedContext
from orionis.container.providers.service_provider import ServiceProvider
from orionis.foundation.application import Application
from orionis.foundation.config.app import App
from orionis.foundation.core_config import get_core_config_mapping
from orionis.foundation.core_paths import CORE_APP_PATHS
from orionis.support.facades import Application as ApplicationFacade
from orionis.support.facades.datetime import DateTime
from orionis.support.structures.freezer import FreezeThaw
from orionis.test import TestCase


def make_application(config: dict[str, object] | None = None) -> Application:
    """
    Create an isolated application without replacing the process singleton.

    Parameters
    ----------
    config : dict[str, object] or None, optional
        Configuration to commit before returning the application.

    Returns
    -------
    Application
        Independent application with initialized container state.
    """
    app = object.__new__(Application)
    Application.__init__(app)
    if config is not None:
        app._Application__bootstrap = {"config": config}
        app._Application__commitConfig()
    return app


def complete_bootstrap(app: Application) -> None:
    """
    Populate the built-in registries for a cache persistence fixture.

    Parameters
    ----------
    app : Application
        Isolated application with the programmatic settings under test.

    Returns
    -------
    None
        Prepare the same complete registries produced during cold startup.
    """
    app._Application__ensureDefaultBootstrap()
    app._Application__loadCoreProviders()
    bootstrap = app._Application__bootstrap
    bootstrap["config"] = dict(get_core_config_mapping(bootstrap["config"]))


class FirstProvider(ServiceProvider):
    """Identify the first provider in registration-order assertions."""


class SecondProvider(ServiceProvider):
    """Identify the second provider in registration-order assertions."""


class TestApplicationConfiguration(TestCase):
    """
    Verify mutable application settings and immutable bootstrap snapshots.

    Check how configuration reaches service providers and the date facade.
    """

    def setUp(self) -> None:
        """
        Detach the test runner's container scope before application registration.

        Returns
        -------
        None
            Application registrations target their own container state.
        """
        self._scope_token = ScopedContext.setCurrentScope(None)

    def tearDown(self) -> None:
        """
        Restore the container scope captured before each test.

        Returns
        -------
        None
            The test runner regains its original container context.
        """
        ScopedContext.reset(self._scope_token)

    def testTimezoneAppliesToProvidersAndTracksRuntimeConfiguration(self) -> None:
        """
        Verify timezone configuration during startup, runtime edits and reset.

        Returns
        -------
        None
            Assert that providers and subsequent date reads see the configured zone.
        """
        if hasattr(time, "tzset"):
            self.addCleanup(time.tzset)
        self.enterContext(patch.dict(os.environ))
        locale_before = locale.setlocale(locale.LC_ALL)
        self.addCleanup(locale.setlocale, locale.LC_ALL, locale_before)
        self.addCleanup(pendulum.set_locale, pendulum.get_locale())
        for attr in ("_timezone", "_locale", "_refresh_timezone"):
            self.enterContext(patch.object(DateTime, attr, getattr(DateTime, attr)))
        self.enterContext(patch.object(DateTime, "_zoneinfo_cache", {}))
        observed = []

        def record_timezone(_provider: FirstProvider) -> None:
            """
            Record the timezone visible inside the provider hook.

            Parameters
            ----------
            _provider : FirstProvider
                Provider instance supplied by the registration or boot hook.

            Returns
            -------
            None
                Append the active timezone to the observations.
            """
            observed.append(DateTime.getTimezone())

        self.enterContext(patch.object(FirstProvider, "register", record_timezone))
        self.enterContext(patch.object(FirstProvider, "boot", record_timezone))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for startup in ("cold", "compiled"):
                app = object.__new__(Application)
                Application.__init__(app, root)
                app.compile(path=str(root / "cache"))
                if startup == "cold":
                    app.withConfigApp(timezone="Asia/Tokyo", key=b"x" * 32)
                    app.withProviders(FirstProvider)
                DateTime._setTimezone("UTC")
                app.create()
                self.assertEqual(observed[-2:], ["Asia/Tokyo", "Asia/Tokyo"])
                app.config("app.timezone", "America/Bogota")
                self.assertEqual(DateTime.now().timezone_name, "America/Bogota")
                self.assertEqual(os.environ["TZ"], "America/Bogota")
                with self.assertRaises(ValueError):
                    app.config("app.timezone", "Invalid/Timezone")
                self.assertEqual(app.config("app.timezone"), "America/Bogota")
                app.config("app")["timezone"] = "Europe/Paris"
                self.assertEqual(DateTime.getZoneInfo().key, "Europe/Paris")
                app.config()["app"] = {"timezone": "Asia/Kolkata"}
                self.assertEqual(DateTime.today().timezone_name, "Asia/Kolkata")
                app.resetRuntimeConfig()
                self.assertEqual(DateTime.getTimezone(), "Asia/Tokyo")
        self.assertEqual(len(observed), 4)

    def testReadsNestedAndFalsyValues(self) -> None:
        """
        Preserve scalar values and return None for absent or unreachable keys.

        Returns
        -------
        None
            Assertions validate nested lookup behavior.
        """
        values = {"false": False, "zero": 0, "empty": "", "null": None}
        app = make_application({"values": values})
        for key, expected in values.items():
            with self.subTest(key=key):
                self.assertEqual(app.config(f"values.{key}"), expected)
        self.assertIsNone(app.config("missing"))
        self.assertIsNone(app.config("values.false.child"))

    def testRepeatedReadsObserveMutationsThroughReturnedMappings(self) -> None:
        """
        Keep cached paths independent of configuration values and object identity.

        Returns
        -------
        None
            Assertions validate externally visible runtime mutations.
        """
        app = make_application({"app": {"debug": False}})
        self.assertFalse(app.config("app.debug"))
        app.config("app")["debug"] = True
        self.assertTrue(app.config("app.debug"))
        app.config()["app"] = {"debug": "replacement"}
        self.assertEqual(app.config("app.debug"), "replacement")
        app.config("app.debug", False)
        self.assertFalse(app.config("app.debug"))

    def testWritesReplaceScalarParentsAndPreserveEmptyKeySegments(self) -> None:
        """
        Create missing mappings while preserving the dot-notation contract.

        Returns
        -------
        None
            Assertions validate nested writes and empty keys.
        """
        app = make_application({"root": False})
        self.assertEqual(app.config("root.child.value", 7), 7)
        self.assertEqual(app.config("root.child.value"), 7)
        app.config("", "empty")
        self.assertEqual(app.config(""), "empty")
        app.config("root..leaf", None)
        self.assertEqual(
            app.config("root"),
            {
                "child": {"value": 7},
                "": {"leaf": None},
            },
        )

    def testResetRestoresBootstrapAfterNestedMutations(self) -> None:
        """
        Restore isolated runtime containers without retaining stale cached values.

        Returns
        -------
        None
            Assertions validate mutable runtime and frozen bootstrap isolation.
        """
        app = make_application({"app": {"debug": False, "items": [1, 2]}})
        app.config("app.items").append(3)
        app.config("app.debug", True)
        self.assertTrue(app.resetRuntimeConfig())
        self.assertFalse(app.config("app.debug"))
        self.assertEqual(app.config("app.items"), [1, 2])

    def testManyDistinctKeysKeepReadsAndWritesCorrect(self) -> None:
        """Bound retained lookup paths while supporting arbitrary configuration keys.

        Returns
        -------
        None
            Assertions validate cache bounds and accesses after cache turnover.
        """
        app = make_application({})
        for index in range(600):
            self.assertEqual(app.config(f"dynamic.item{index}", index), index)
        self.assertLessEqual(
            application_module._parse_config_key.cache_info().currsize,
            256,
        )
        for index in range(600):
            self.assertEqual(app.config(f"dynamic.item{index}"), index)
        self.assertLessEqual(
            application_module._parse_config_key.cache_info().currsize,
            256,
        )

    def testCacheOverflowPreservesFrequentlyReadPaths(self) -> None:
        """
        Keep frequently used paths cached while unrelated configuration keys vary.

        Returns
        -------
        None
            Assertions validate bounded storage and a hit for the frequent key.
        """
        app = make_application({"stable": {"value": 7}})
        for index in range(600):
            self.assertEqual(app.config("stable.value"), 7)
            app.config(f"dynamic.item{index}", index)
        cache_info = application_module._parse_config_key.cache_info
        previous_hits = cache_info().hits
        self.assertEqual(app.config("stable.value"), 7)
        self.assertEqual(cache_info().hits, previous_hits + 1)
        self.assertLessEqual(cache_info().currsize, 256)

    def testAccessRejectsUnconfiguredApplicationsAndInvalidKeys(self) -> None:
        """
        Report initialization and key-type errors before traversing configuration.

        Returns
        -------
        None
            Assertions validate the public error contract.
        """
        app = make_application()
        with self.assertRaises(RuntimeError):
            app.config("app.debug")
        app = make_application({})
        for key in (1, [], {}):
            with self.subTest(key=key), self.assertRaises(TypeError):
                app.config(key)
        with self.assertRaises(TypeError):
            app.config(None, True)

    def testPathOverridesPreserveStringAndPathResolution(self) -> None:
        """
        Resolve defaults and overrides using their existing base-directory rules.

        Returns
        -------
        None
            Assertions validate default paths and supported override forms.
        """
        app = make_application()
        app.withConfigPaths(
            config="custom/config",
            routes=Path("custom/routes"),
            storage=None,
            ignored="ignored/path",
        )
        app._Application__commitConfig()
        self.assertEqual(app.path("root"), app.basePath)
        self.assertEqual(app.path("config"), (app.basePath / "custom/config").resolve())
        self.assertEqual(app.path("routes"), Path("custom/routes").resolve())
        self.assertEqual(app.path("storage"), (app.basePath / "storage").resolve())
        self.assertEqual(set(app.path()), {"root", *CORE_APP_PATHS})

    def testRegisteringAnExistingProviderRestoresItsPriority(self) -> None:
        """
        Keep eager providers unique and move re-registered providers to the front.

        Returns
        -------
        None
            Assertions validate provider ordering and metadata.
        """
        app = make_application()
        app.withProviders(FirstProvider, SecondProvider, FirstProvider)
        eager = app._Application__bootstrap["providers"]["eager"]
        self.assertEqual(
            list(eager),
            [
                f"{FirstProvider.__module__}.{FirstProvider.__name__}",
                f"{SecondProvider.__module__}.{SecondProvider.__name__}",
            ],
        )

    def testSectionOverridesReplaceValuesOnlyDuringMutableBootstrap(self) -> None:
        """
        Verify chaining, replacement and immutability for typed section setters.

        Returns
        -------
        None
            Ensure compiled state takes precedence over the bootstrap lock.
        """
        sections = (
            ("App", "app", {"debug": True}),
            ("Auth", "auth", {"identity": {}}),
            ("Mcp", "mcp", {"max_request_size": 1024}),
            ("Cache", "cache", {"prefix": "test"}),
            ("Http", "http", {"monitor_disconnects": True}),
            ("HttpClient", "http_client", {"read_timeout": 3.0}),
            ("Vite", "vite", {"build_directory": "build"}),
            ("OpenAPI", "openapi", {"spec_version": "3.1.0"}),
            ("Database", "database", {"default": "sqlite"}),
            ("Filesystems", "filesystems", {"default": "local"}),
            ("Logging", "logging", {"queue_capacity": 10}),
            ("Mail", "mail", {"mailers": {}}),
            ("Queue", "queue", {"worker": {}}),
            ("Session", "session", {"lifetime": 30}),
            ("Testing", "testing", {"fail_fast": True}),
        )
        for suffix, section, overrides in sections:
            with self.subTest(section=section):
                app = make_application()
                configure = getattr(app, f"withConfig{suffix}")
                self.assertIs(configure(**overrides), app)
                config = app._Application__bootstrap["config"]
                self.assertEqual(config[section], overrides)
                self.assertIs(configure(), app)
                self.assertEqual(config[section], {})
                app._Application__booted = True
                with self.assertRaisesRegex(RuntimeError, "Cannot modify config"):
                    configure(**overrides)
                app._Application__is_compiled = True
                self.assertIs(configure(**overrides), app)
                self.assertEqual(config[section], {})

    def testCompiledInertiaOverridesRemainAvailableForReconciliation(self) -> None:
        """
        Retain new page options separately from the cached configuration.

        Returns
        -------
        None
            Verify the next bootstrap can compare the old and current declarations.
        """
        app = make_application()
        self.assertIs(app.withConfigInertia(version="first"), app)
        bootstrap = app._Application__bootstrap
        app._Application__is_compiled = True
        self.assertIs(app.withConfigInertia(version="second"), app)
        self.assertEqual(bootstrap["config"]["inertia"], {"version": "first"})
        self.assertEqual(bootstrap["page_options"], {"version": "first"})
        self.assertEqual(app._Application__page_options, {"version": "second"})

    def testInvalidKnownPathDoesNotReplaceConfiguredDirectories(self) -> None:
        """
        Reject invalid path values instead of silently selecting default locations.

        Returns
        -------
        None
            Preserve the previous directory mapping after failed validation.
        """
        app = make_application()
        app.withConfigPaths(storage="private-state")
        before = app._Application__bootstrap["paths"]
        for value in (False, 0, []):
            with self.subTest(value=value), self.assertRaises(TypeError):
                app.withConfigPaths(storage=value)
            self.assertIs(app._Application__bootstrap["paths"], before)

    def testCompiledSnapshotRoundTripsWithoutMutatingBootstrap(self) -> None:
        """
        Persist a bootstrap snapshot while leaving its mutable containers intact.

        Returns
        -------
        None
            Assertions validate cache serialization and configuration integrity.
        """
        app = make_application()
        app.withConfigApp(debug=False, nested={"items": [1, 2]})
        bootstrap = app._Application__bootstrap
        expected = FreezeThaw.thaw(bootstrap)
        with tempfile.TemporaryDirectory() as directory:
            cache = FileBasedCache(Path(directory), "config")
            app._Application__compiled = True
            app._Application__compiled_state_store = cache
            app._Application__persistCompiledState()
            self.assertIs(app._Application__bootstrap, bootstrap)
            self.assertEqual(bootstrap, expected)
            self.assertEqual(cache.get(), expected)

    def testBootstrapMetadataCopiesRemainIndependent(self) -> None:
        """
        Isolate mutable bootstrap descriptors from other application snapshots.

        Returns
        -------
        None
            Changes to one descriptor never affect the next bootstrap snapshot.
        """
        app = make_application()
        first = app._Application__defaultBootstrap()
        second = app._Application__defaultBootstrap()
        first["kernels"]["KernelHTTP"]["class"] = "CustomKernel"
        first["exception_handler"]["class"] = "CustomHandler"
        first["scheduler"]["class"] = "CustomScheduler"
        self.assertEqual(second["kernels"]["KernelHTTP"]["class"], "KernelHTTP")
        self.assertEqual(second["exception_handler"]["class"], "BaseExceptionHandler")
        self.assertEqual(second["scheduler"]["class"], "BaseScheduler")
        self.assertNotIn("commands", second)

    def testCreateCapturesCallerAndInitializesOnlyOnce(self) -> None:
        """
        Retain entry-point detection and idempotent application creation.

        Returns
        -------
        None
            Assertions validate caller metadata and one bootstrap invocation.
        """
        app = make_application()
        boot_calls = []

        def load_config() -> None:
            """
            Commit a configuration without discovering external application files.

            Returns
            -------
            None
                The isolated application has a readable configuration snapshot.
            """
            boot_calls.append(None)
            app._Application__bootstrap = {
                "config": {"app": {"env": "testing", "debug": False}},
                "paths": {
                    "storage_framework": app.basePath / "storage" / "framework",
                },
                "providers": {},
            }
            app._Application__commitConfig()

        app._Application__load = load_config
        self.assertIsNone(app.entryPoint)
        self.assertIs(app.create(), app)
        self.assertIs(app.create(), app)
        self.assertEqual(len(boot_calls), 1)
        self.assertTrue(app.isBooted)
        self.assertEqual(app._Application__entry_point, __file__)
        self.assertEqual(
            app.entryPoint,
            "tests.foundation.test_application_config:app",
        )

    def testCompileLoadsAndCommitsPreviouslyPersistedConfiguration(self) -> None:
        """
        Reuse a compiled snapshot through the public cache-configuration method.

        Returns
        -------
        None
            Assertions validate cold-cache persistence and warm-cache loading.
        """
        with tempfile.TemporaryDirectory() as directory:
            first = make_application()
            first.compile(path=directory)
            first.withConfigApp(
                version="2.3.1",
                debug=False,
                settings={"values": [1, 2]},
            )
            complete_bootstrap(first)
            first._Application__persistCompiledState()
            second = make_application()
            second.compile(path=directory)
            self.assertTrue(second.compiled)
            self.assertEqual(second.compiledPath, Path(directory).resolve())
            self.assertFalse(second.config("app.debug"))
            self.assertEqual(second.config("app.version"), "2.3.1")
            self.assertEqual(second.config("app.settings.values"), [1, 2])
            second.withConfigApp(debug=True)
            self.assertFalse(second.config("app.debug"))

    def testIncompleteRegistriesInvalidateCompiledBootstrap(self) -> None:
        """
        Rebuild snapshots missing any built-in section or provider.

        Returns
        -------
        None
            Exercise the public cache path with independent configuration registries.
        """
        with tempfile.TemporaryDirectory() as directory:
            first = make_application()
            first.compile(path=directory)
            complete_bootstrap(first)
            first._Application__persistCompiledState()
            store = first._Application__compiled_state_store
            original = store.get()
            for section in ("inertia", "mail", "realtime", "vite"):
                snapshot = store.get()
                snapshot["config"].pop(section)
                store.save(snapshot)
                app = make_application()
                app.compile(path=directory)
                self.assertFalse(app._Application__is_compiled)
                store.save(original)
            for section, legacy in (
                ("inertia", {"version": "legacy"}),
                ("vite", {"build_directory": "custom"}),
            ):
                snapshot = store.get()
                snapshot["config"][section] = legacy
                store.save(snapshot)
                app = make_application()
                app.compile(path=directory)
                self.assertFalse(app._Application__is_compiled)
                store.save(original)
            snapshot = store.get()
            snapshot["config"]["app"].pop("version")
            store.save(snapshot)
            app = make_application()
            app.compile(path=directory)
            self.assertFalse(app._Application__is_compiled)
            store.save(original)
            snapshot = store.get()
            snapshot["config"]["openapi"]["info"].update(title=None, version=None)
            store.save(snapshot)
            app = make_application()
            app.compile(path=directory)
            self.assertFalse(app._Application__is_compiled)
            store.save(original)
            snapshot = store.get()
            provider = next(iter(snapshot["providers"]["eager"]))
            snapshot["providers"]["eager"].pop(provider)
            store.save(snapshot)
            app = make_application()
            app.compile(path=directory)
            self.assertFalse(app._Application__is_compiled)
            store.save(original)
            warm = make_application()
            warm.compile(path=directory)
            self.assertTrue(warm._Application__is_compiled)

    def testCustomDataclassFieldsAndSectionsSurviveColdAndWarmStartup(self) -> None:
        """
        Preserve extension fields on a built-in section and custom sections.

        Returns
        -------
        None
            Verify a compiled restart restores both dataclasses without discovery.
        """

        @dataclass(frozen=True, kw_only=True)
        class TenantApp(App):
            """
            Extend the built-in application settings.

            Tenant selection belongs to this application.
            """

            tenant: str = "public"

        @dataclass(frozen=True, kw_only=True)
        class Billing:
            """
            Declare a configuration section owned by the application.

            Its currency survives a warm restart.
            """

            currency: str = "COP"

        discovered = {
            ("app", __name__, "TenantApp", TenantApp),
            ("billing", __name__, "Billing", Billing),
        }
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(
                application_module.ModuleInspector,
                "discoverFrozenDataclasses",
                return_value=discovered,
            ) as discover,
        ):
            for compiled in (False, True):
                app = object.__new__(Application)
                Application.__init__(app, base_path=Path(directory))
                app.compile(path=directory)
                self.assertEqual(app._Application__is_compiled, compiled)
                app.withConfigApp(tenant="programmatic", region="andes")
                app.create()
                self.assertEqual(app.config("app.tenant"), "public")
                self.assertEqual(app.config("app.region"), "andes")
                self.assertEqual(app.config("billing.currency"), "COP")
            discover.assert_called_once()

    def testViteSettingsSurviveDiscoveryAndCompiledStartup(self) -> None:
        """
        Restore effective Vite settings after compiling the application.

        Returns
        -------
        None
            Verify that project fields override only the defaults they declare.
        """

        @dataclass(frozen=True, kw_only=True)
        class ProjectVite:
            """Override the public build directory in a project configuration."""

            build_directory: str = "frontend"

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(
                application_module.ModuleInspector,
                "discoverFrozenDataclasses",
                return_value={("vite", __name__, "ProjectVite", ProjectVite)},
            ) as discover,
        ):
            for compiled in (False, True):
                app = object.__new__(Application)
                Application.__init__(app, base_path=Path(directory))
                app.compile(path=directory)
                self.assertEqual(app._Application__is_compiled, compiled)
                self.assertIs(
                    app.withConfigVite(
                        build_directory="other",
                        hot_file="runtime/vite.hot",
                        manifest_filename="assets.json",
                        dev_origin="https://vite.example.test",
                    ),
                    app,
                )
                app.create()
                self.assertEqual(app.config("vite.build_directory"), "frontend")
                self.assertEqual(app.config("vite.hot_file"), "runtime/vite.hot")
                self.assertEqual(app.config("vite.manifest_filename"), "assets.json")
                self.assertEqual(
                    app.config("vite.dev_origin"),
                    "https://vite.example.test",
                )
            discover.assert_called_once()

    def testProgrammaticSectionsUseTheirRegisteredEntityOnColdStartup(self) -> None:
        """
        Validate unrelated programmatic settings through their registered schemas.

        Returns
        -------
        None
            Reject malformed cache and realtime sections before persisting them.
        """
        with tempfile.TemporaryDirectory() as directory:
            for key, fields in (
                ("cache", {"prefix": 42}),
                ("realtime", {"max_message_size": 0}),
                ("vite", {"manifest_filename": "../secret.json"}),
            ):
                with self.subTest(section=key):
                    app = object.__new__(Application)
                    Application.__init__(app, base_path=Path(directory))
                    app.compile(path=directory)
                    app._Application__ensureDefaultBootstrap()
                    app._Application__bootstrap["config"][key] = fields
                    with self.assertRaises((TypeError, ValueError)):
                        app.create()
                    self.assertIsNone(app._Application__compiled_state_store.get())

    def testCompiledPathsInvalidateWhenCorePathDefinitionsChange(self) -> None:
        """
        Rebuild older path snapshots when framework directory definitions change.

        Returns
        -------
        None
            Assert invalidation adds new paths and warm caches remain reusable.
        """
        realtime_keys = (
            "app_realtime",
            "app_realtime_sockets",
            "app_realtime_hubs",
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            definitions = root / "core_paths.py"
            definitions.write_text("paths = ('app',)\n", encoding="utf-8")
            cache_path = str(root / "cache")
            with patch.object(application_module, "_CORE_PATHS_PATH", definitions):
                first = make_application()
                first.compile(path=cache_path)
                first.withConfigPaths(app_services="custom/services")
                complete_bootstrap(first)
                for key in realtime_keys:
                    first._Application__bootstrap["paths"].pop(key)
                first._Application__persistCompiledState()

                warm = make_application()
                warm.compile(path=cache_path)
                self.assertTrue(warm._Application__is_compiled)
                self.assertIsNone(warm.path("app_realtime_sockets"))

                definitions.write_text(
                    f"paths = ('app', {realtime_keys!r})\n",
                    encoding="utf-8",
                )
                updated = make_application()
                updated.compile(path=cache_path)
                self.assertFalse(updated._Application__is_compiled)
                updated.withConfigPaths(app_services="custom/services")
                complete_bootstrap(updated)
                updated._Application__persistCompiledState()
                updated._Application__commitConfig()
                for key in realtime_keys:
                    self.assertEqual(
                        updated.path(key),
                        updated.basePath / CORE_APP_PATHS[key],
                    )
                self.assertEqual(
                    updated.path("app_services"),
                    updated.basePath / "custom" / "services",
                )
                cached = make_application()
                cached.compile(path=cache_path)
                self.assertTrue(cached._Application__is_compiled)
                for key in realtime_keys:
                    self.assertEqual(cached.path(key), updated.path(key))

    def testRoutingResultsRemainIsolatedMutableLists(self) -> None:
        """
        Return independent lists when exposing frozen routing configuration.

        Returns
        -------
        None
            Assertions validate routing result types and snapshot isolation.
        """
        app = make_application()
        route = Path("routes/api.py")
        app._Application__bootstrap = {
            "routing": {"api": [route], "health": "/health"},
        }
        app._Application__commitConfig()
        app.routingPaths("api").clear()
        app.routingPaths()["api"].append(Path("routes/other.py"))
        self.assertEqual(app.routingPaths("api"), [route])
        self.assertIsNone(app.routingPaths("health"))

    def testDocumentationRouteHasIndependentKeywordOnlyConfiguration(self) -> None:
        """
        Preserve positional route arguments and expose a canonical docs path.

        Returns
        -------
        None
            Check defaults, explicit paths and the routing snapshot.
        """
        app = make_application()
        self.assertIsNone(app.routeDocs)
        self.assertEqual(app.routeHealthCheck, "/up")
        self.assertIs(app.withRouting(), app)
        self.assertIsNone(app.routeDocs)
        self.assertEqual(app.routeHealthCheck, "/up")
        app.withRouting(None, None, None, "/ready", None, docs="api//reference/")
        self.assertEqual(app.routeHealthCheck, "/ready")
        self.assertEqual(app.routeDocs, "/api/reference")
        with self.assertRaises(TypeError):
            app.withRouting(None, None, None, None, None, "/docs")
        app._Application__commitConfig()
        self.assertEqual(app.routingPaths()["docs"], "/api/reference")
        self.assertIsNone(app.routingPaths("docs"))

    async def testRoutingFacadePreservesBootstrapLock(self) -> None:
        """
        Reject routing changes through deferred and pinned facade dispatch.

        Returns
        -------
        None
            Keep the route configured through the instance before boot.
        """
        app = make_application()
        self.assertIs(app.withRouting(docs="/docs", inertia=None), app)
        with (
            patch.object(ApplicationFacade, "_application", app),
            patch.object(ApplicationFacade, "_pinned_instance", None),
        ):
            deferred = ApplicationFacade.withRouting(docs="/other", inertia=None)
            with self.assertRaisesRegex(RuntimeError, "not booted"):
                await deferred
            app._Application__booted = True
            with patch.object(ApplicationFacade, "resolve", return_value=app):
                with self.assertRaisesRegex(RuntimeError, "Cannot modify"):
                    await ApplicationFacade.withRouting(docs="/other", inertia=None)
                await ApplicationFacade.pin()
                with self.assertRaisesRegex(RuntimeError, "Cannot modify"):
                    ApplicationFacade.withRouting(docs="/other", inertia=None)
        self.assertEqual(app.routeDocs, "/docs")

    def testDocumentationRouteRejectsInvalidConfiguration(self) -> None:
        """
        Reject dynamic or ambiguous paths before replacing prior options.

        Returns
        -------
        None
            A failed configuration change preserves explicit opt-out.
        """
        app = make_application().withRouting(docs=None)
        with self.assertRaisesRegex(TypeError, "docs"):
            app.withRouting(docs=False)
        for path in ("", "   ", "/{slug}", "/docs?q=1", "/a/../b", "/a#b", "/a\nb"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "docs"):
                app.withRouting(docs=path)
        self.assertIsNone(app.routeDocs)
        self.assertEqual(app.routeHealthCheck, "/up")

    def testCompiledRoutingKeepsMissingOrNullDocsDisabled(self) -> None:
        """
        Keep an absent documentation route disabled after restoring bootstrap.

        Returns
        -------
        None
            Legacy snapshots receive the same default as a new application.
        """
        with tempfile.TemporaryDirectory() as directory:
            cold = make_application()
            cold.compile(path=directory)
            cold.withRouting(docs=None)
            complete_bootstrap(cold)
            cold._Application__persistCompiledState()
            warm = make_application()
            warm.compile(path=directory)
            self.assertTrue(warm._Application__is_compiled)
            self.assertIsNone(warm.routeDocs)
            self.assertIsNone(warm.routingPaths()["docs"])

            del cold._Application__bootstrap["routing"]["docs"]
            del cold._Application__bootstrap["docs_opt_in"]
            cold._Application__persistCompiledState()
            legacy = make_application()
            legacy.compile(path=directory)
            self.assertTrue(legacy._Application__is_compiled)
            self.assertIsNone(legacy.routeDocs)

    def testCompiledRoutingRequiresExplicitDocumentationOptIn(self) -> None:
        """
        Rebuild old snapshots whose documentation path might have been implicit.

        Returns
        -------
        None
            Only a known explicit path survives a warm bootstrap.
        """
        with tempfile.TemporaryDirectory() as directory:
            cold = make_application()
            cold.compile(path=directory)
            cold.withRouting(docs="/docs")
            complete_bootstrap(cold)
            cold._Application__persistCompiledState()
            warm = make_application()
            warm.compile(path=directory)
            self.assertTrue(warm._Application__is_compiled)
            self.assertEqual(warm.routeDocs, "/docs")
            self.assertEqual(warm.routingPaths()["docs"], "/docs")
            self.assertNotIn("docs_opt_in", warm.routingPaths())

            del cold._Application__bootstrap["docs_opt_in"]
            cold._Application__persistCompiledState()
            legacy = make_application()
            legacy.compile(path=directory)
            self.assertFalse(legacy._Application__is_compiled)
            self.assertIsNone(legacy.routeDocs)
            legacy.withRouting(health="/ready")
            self.assertEqual(legacy.routeHealthCheck, "/ready")
            self.assertIsNone(legacy.routeDocs)
