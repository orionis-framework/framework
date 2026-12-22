# ruff: noqa: PT009, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.test.cases.case``."""

import asyncio
import contextvars
import fnmatch
import inspect
import re
import unittest
from types import SimpleNamespace
from orionis.foundation.contracts.application import IApplication
from orionis.mcp.protocol.constants import MCP_PROTOCOL_VERSION
from orionis.mcp.server.primitives import Server
from orionis.test import TestCase
from orionis.test.cases import TestCase as PackageTestCase
from orionis.test.cases.case import (
    _DEFAULT_PATTERN,
    _LIFECYCLE_HOOKS,
    _METHOD_PATTERN,
)
from orionis.test.cases.case import TestCase as CoreTestCase

# Value returned by the probe method to prove the wrapper forwards results.
_PROBE_RESULT: str = "probe-executed"

# Lifecycle hook names that must never be wrapped by the application invoker.
_EXPECTED_HOOKS: frozenset[str] = frozenset(
    {
        "setUp",
        "tearDown",
        "setUpClass",
        "tearDownClass",
        "asyncSetUp",
        "asyncTearDown",
    },
)


def _probe_method(_self: object) -> str:
    """
    Return a sentinel value so wrapped execution can be observed.

    Parameters
    ----------
    _self : object
        Unused instance receiving the wrapped probe call.

    Returns
    -------
    str
        Sentinel proving that wrapped execution forwards the result.
    """
    return _PROBE_RESULT


def _make_probe(name: str, member: object) -> type:
    """
    Create a throwaway TestCase subclass exposing a single member.

    Parameters
    ----------
    name : str
        Attribute name exposed on the generated test class.
    member : object
        Member assigned to that attribute.

    Returns
    -------
    type
        Temporary TestCase subclass exposing the supplied member.
    """
    return type("_Probe", (CoreTestCase,), {name: member})


class _McpServer(Server):
    """Expose an empty server through the ordinary test case."""

    name = "test-case-mcp"
    version = "1.0.0"


class TestTestCaseDefinition(TestCase):
    """Test test case definition."""

    def testDerivesFromIsolatedAsyncioTestCase(self) -> None:
        """Derive from the asynchronous test case of the standard library.

        Validates that coroutine test methods are supported natively by
        every Orionis test case.

        Returns
        -------
        None
            No return value.
        """
        ancestors = [base.__name__ for base in CoreTestCase.__mro__]
        self.assertIn("IsolatedAsyncioTestCase", ancestors)

    def testDerivesFromStandardTestCase(self) -> None:
        """Derive from the standard library test case.

        Validates that the full assertion API is inherited without
        re-implementation.

        Returns
        -------
        None
            No return value.
        """
        ancestors = [base.__name__ for base in CoreTestCase.__mro__]
        self.assertIn("TestCase", ancestors)

    async def testAsyncioDebugUsesPracticalSlowCallbackThreshold(self) -> None:
        """
        Keep debug enabled while avoiding routine slow-task messages.

        Returns
        -------
        None
            Assert enabled debugging with a practical slow-callback threshold.
        """
        loop = asyncio.get_running_loop()
        self.assertTrue(loop.get_debug())
        self.assertEqual(loop.slow_callback_duration, 1.0)

    def testPackageExportsTheSameClass(self) -> None:
        """Export a single test case class from every public entry point.

        Validates that the module and package shortcuts resolve to the
        very same object.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(TestCase, CoreTestCase)
        self.assertIs(PackageTestCase, CoreTestCase)

    def testDefaultPatternIsCompiled(self) -> None:
        """Compile the default discovery pattern once at import time.

        Validates that method matching never pays for repeated glob
        translation.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(_DEFAULT_PATTERN, re.Pattern)
        self.assertEqual(_DEFAULT_PATTERN.pattern, fnmatch.translate("test*"))

    def testUnconfiguredContextUsesTheDefaultPattern(self) -> None:
        """Fall back to the default pattern when nothing was configured.

        Validates the value observed by a context that never called the
        pattern setter.

        Returns
        -------
        None
            Check the identity of ``pattern``.
        """
        pattern = contextvars.Context().run(_METHOD_PATTERN.get)
        self.assertIs(pattern, _DEFAULT_PATTERN)

    def testLifecycleHooksAreExcludedFromWrapping(self) -> None:
        """Declare the complete catalogue of protected lifecycle hooks.

        Validates that setup and teardown callbacks are never routed
        through the dependency injection container.

        Returns
        -------
        None
            Check the value of ``_LIFECYCLE_HOOKS`` against the expected result.
        """
        self.assertEqual(_LIFECYCLE_HOOKS, _EXPECTED_HOOKS)


class TestTestCaseMethodPattern(TestCase):
    """Test test case method pattern."""

    def testCustomPatternReplacesTheDefault(self) -> None:
        """Match method names against a freshly supplied glob pattern.

        Validates that the compiled expression reflects the configured
        pattern instead of the default one.

        Returns
        -------
        None
            No return value.
        """
        CoreTestCase.setMethodPattern("check*")
        self.assertIsNotNone(_METHOD_PATTERN.get().match("checkSomething"))
        self.assertIsNone(_METHOD_PATTERN.get().match("testSomething"))

    def testPatternIsStoredAsCompiledExpression(self) -> None:
        """Store the configured pattern as a compiled regular expression.

        Validates that arbitrary glob syntax is translated once and
        reused for every lookup.

        Returns
        -------
        None
            No return value.
        """
        CoreTestCase.setMethodPattern("verify_*")
        self.assertIsInstance(_METHOD_PATTERN.get(), re.Pattern)
        self.assertIsNotNone(_METHOD_PATTERN.get().match("verify_something"))

    def testDefaultPatternIsRestorable(self) -> None:
        """Restore the default behaviour by reapplying the default pattern.

        Validates that the engine can hand back control to conventional
        discovery after a custom run.

        Returns
        -------
        None
            No return value.
        """
        CoreTestCase.setMethodPattern("check*")
        CoreTestCase.setMethodPattern("test*")
        self.assertIsNotNone(_METHOD_PATTERN.get().match("testSomething"))
        self.assertIsNone(_METHOD_PATTERN.get().match("checkSomething"))

    async def testPatternDoesNotLeakOutOfTheRunningTask(self) -> None:
        """Keep a configured pattern inside the task that requested it.

        Validates that two runs executing at the same time never
        overwrite the discovery pattern of each other.

        Returns
        -------
        None
            No return value.
        """

        async def _configure() -> str:
            """Set this task's pattern and return its compiled form.

            Returns
            -------
            str
                Pattern string observed by the running task.
            """
            CoreTestCase.setMethodPattern("check*")
            return _METHOD_PATTERN.get().pattern

        inner = await asyncio.create_task(_configure())
        self.assertEqual(inner, fnmatch.translate("check*"))
        self.assertIsNone(_METHOD_PATTERN.get().match("checkSomething"))


class TestTestCaseWrapping(TestCase):
    """Test test case wrapping."""

    async def testIndividualMethodDiscoveryPreservesInjection(self) -> None:
        """Load an individual unittest method without mistaking it for a factory.

        Returns
        -------
        None
            No return value.
        """
        calls = []

        class _DiscoveryProbe(CoreTestCase):
            """Expose one injectable method to the standard name loader."""

            def testInjected(self, app: IApplication) -> None:
                """Record the application supplied by the native container.

                Parameters
                ----------
                app : IApplication
                    Application injected while the selected test runs.

                Returns
                -------
                None
                    Check that ``app`` is an instance of ``IApplication``.
                """
                self.assertIsInstance(app, IApplication)
                calls.append(app)

        suite = unittest.TestLoader().loadTestsFromName(
            "Case.testInjected",
            SimpleNamespace(Case=_DiscoveryProbe),
        )
        result = await asyncio.to_thread(suite.run, unittest.TestResult())
        self.assertEqual(result.testsRun, 1)
        self.assertTrue(result.wasSuccessful(), result.errors)
        self.assertEqual(len(calls), 1)

    def testMatchingMethodIsWrapped(self) -> None:
        """Wrap the selected method with an asynchronous invoker.

        Validates that the instance shadows the class attribute with a
        coroutine function bound to the application context.

        Returns
        -------
        None
            No return value.
        """
        probe = _make_probe("testProbe", _probe_method)("testProbe")
        self.assertIn("testProbe", probe.__dict__)
        self.assertTrue(inspect.iscoroutinefunction(probe.testProbe))

    def testWrappedMethodKeepsItsIdentity(self) -> None:
        """Preserve the name and docstring of the wrapped method.

        Validates that reporting keeps showing the original method
        metadata after wrapping.

        Returns
        -------
        None
            No return value.
        """
        probe = _make_probe("testProbe", _probe_method)("testProbe")
        self.assertEqual(probe.testProbe.__name__, "_probe_method")
        self.assertEqual(probe.testProbe.__doc__, _probe_method.__doc__)

    async def testWrappedMethodRunsThroughTheApplication(self) -> None:
        """Execute the wrapped method through the application invoker.

        Validates that the returned value of the original method is
        forwarded to the caller unchanged.

        Returns
        -------
        None
            No return value.
        """
        probe = _make_probe("testProbe", _probe_method)("testProbe")
        self.assertEqual(await probe.testProbe(), _PROBE_RESULT)

    def testNonMatchingMethodIsNotWrapped(self) -> None:
        """Leave methods that do not match the pattern untouched.

        Validates that helper methods keep their synchronous behaviour.

        Returns
        -------
        None
            No return value.
        """
        probe = _make_probe("checkProbe", _probe_method)("checkProbe")
        self.assertNotIn("checkProbe", probe.__dict__)
        self.assertEqual(probe.checkProbe(), _PROBE_RESULT)

    def testPrivateMethodIsNotWrapped(self) -> None:
        """Leave underscore prefixed methods untouched.

        Validates that internal helpers are excluded even when the
        configured pattern would match them.

        Returns
        -------
        None
            No return value.
        """
        CoreTestCase.setMethodPattern("*")
        probe = _make_probe("_probe", _probe_method)("_probe")
        self.assertNotIn("_probe", probe.__dict__)

    def testLifecycleHookIsNotWrapped(self) -> None:
        """Leave lifecycle hooks untouched under a permissive pattern.

        Validates that setup callbacks keep the semantics expected by
        the standard library runner.

        Returns
        -------
        None
            No return value.
        """
        CoreTestCase.setMethodPattern("set*")
        probe = _make_probe("setUp", _probe_method)("setUp")
        self.assertNotIn("setUp", probe.__dict__)

    def testNonCallableAttributeIsNotWrapped(self) -> None:
        """Leave non callable attributes untouched.

        Validates that only executable members are routed through the
        application invoker.

        Returns
        -------
        None
            No return value.
        """
        probe = _make_probe("testValue", 7)("testValue")
        self.assertNotIn("testValue", probe.__dict__)
        self.assertEqual(probe.testValue, 7)

    def testDefaultMethodNameIsNotWrapped(self) -> None:
        """Leave the default runTest placeholder untouched.

        Validates that instantiating a case without an explicit method
        name performs no wrapping at all.

        Returns
        -------
        None
            No return value.
        """
        probe = _make_probe("testProbe", _probe_method)()
        self.assertNotIn("testProbe", probe.__dict__)


class TestTestCaseResolution(TestCase):
    """Test test case resolution."""

    async def testMcpReusesTheRunnerApplication(self, app: IApplication) -> None:
        """Use MCP support through the standard test case and runner application.

        Parameters
        ----------
        app : IApplication
            Booted application injected by the Orionis test runner.

        Returns
        -------
        None
            Verify discovery succeeds without constructing another application.
        """
        client = await self.mcp(_McpServer)
        self.assertIsInstance(client.app, IApplication)
        self.assertIs(client.app, app)
        response = await client.request("server/discover")
        response.assertOk()
        self.assertEqual(response.message["result"]["resultType"], "complete")
        self.assertEqual(
            response.message["result"]["supportedVersions"],
            [MCP_PROTOCOL_VERSION],
        )

    def testResolveTestReturnsCoroutineFunction(self) -> None:
        """Return a coroutine function from the resolver.

        Validates that wrapped methods are always awaited by the
        asynchronous runner.

        Returns
        -------
        None
            No return value.
        """
        probe = _make_probe("testProbe", _probe_method)("testProbe")
        wrapped = probe._resolveTest(_probe_method)
        self.assertTrue(inspect.iscoroutinefunction(wrapped))

    async def testResolveTestExecutesTheWrappedCallable(self) -> None:
        """Execute the wrapped callable and forward its produced value.

        Validates that the resolver keeps the calling convention of the
        original bound method intact.

        Returns
        -------
        None
            No return value.
        """
        probe = _make_probe("checkProbe", _probe_method)("checkProbe")
        wrapped = probe._resolveTest(probe.checkProbe)
        self.assertEqual(await wrapped(), _PROBE_RESULT)
