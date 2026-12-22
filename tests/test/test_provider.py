# ruff: noqa: PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.test.provider``."""

from orionis.container.providers.deferrable_provider import DeferrableProvider
from orionis.container.providers.service_provider import ServiceProvider
from orionis.test import TestCase
from orionis.test import provider as provider_module
from orionis.test.contracts.engine import ITestingEngine
from orionis.test.core.engine import TestingEngine
from orionis.test.provider import TestingProvider


class _StubApp:
    """Provide an application double recording every binding it receives."""

    __slots__ = ("singletons",)

    def __init__(self) -> None:
        """
        Initialize an empty binding recorder.

        Returns
        -------
        None
            Prepare an independent list of singleton bindings.
        """
        self.singletons: list[tuple[object, object]] = []

    def singleton(self, abstract: object, concrete: object) -> None:
        """
        Record a singleton binding request.

        Parameters
        ----------
        abstract : object
            Service contract requested by the provider.
        concrete : object
            Implementation registered for the contract.

        Returns
        -------
        None
            Append the requested binding to the captured singleton list.
        """
        self.singletons.append((abstract, concrete))


class _StubFacade:
    """Provide a testing facade double counting how many times it was pinned."""

    __slots__ = ("pinned",)

    def __init__(self) -> None:
        """
        Initialize the facade pin counter.

        Returns
        -------
        None
            Set the facade pin counter to zero.
        """
        self.pinned: int = 0

    async def pin(self) -> None:
        """
        Count a pin invocation.

        Returns
        -------
        None
            Increment the facade pin counter.
        """
        self.pinned += 1


class TestTestingProviderDefinition(TestCase):
    """Test testing provider definition."""

    def testExtendsServiceProvider(self) -> None:
        """Extend the base service provider.

        Validates that the provider participates in the standard
        register and boot lifecycle.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(issubclass(TestingProvider, ServiceProvider))

    def testIsDeferrable(self) -> None:
        """Declare the provider as deferrable.

        Validates that the testing engine is only built when it is
        actually requested.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(issubclass(TestingProvider, DeferrableProvider))

    def testPublishesTheEngineContract(self) -> None:
        """Publish the testing engine contract as the deferred service.

        Validates the key the container uses to trigger the deferred
        registration.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(TestingProvider.provides(), [ITestingEngine])

    def testStoresTheApplicationReference(self) -> None:
        """Keep the application instance received at construction time.

        Validates that bindings are performed against the container that
        created the provider.

        Returns
        -------
        None
            No return value.
        """
        app = _StubApp()
        self.assertIs(TestingProvider(app).app, app)  # type: ignore[arg-type]


class TestTestingProviderRegistration(TestCase):
    """Test testing provider registration."""

    def testRegisterBindsTheEngineAsSingleton(self) -> None:
        """Bind the concrete engine to its contract as a singleton.

        Validates that every consumer shares the same configured
        engine.

        Returns
        -------
        None
            Check the value of ``app.singletons`` against the expected result.
        """
        app = _StubApp()
        TestingProvider(app).register()  # type: ignore[arg-type]
        self.assertEqual(app.singletons, [(ITestingEngine, TestingEngine)])

    def testRegisterIsIdempotent(self) -> None:
        """Repeat the same binding when registration runs twice.

        Validates that a deferred provider re-registered by the
        container never changes the published binding.

        Returns
        -------
        None
            Check the value of ``app.singletons`` against the expected result.
        """
        app = _StubApp()
        provider = TestingProvider(app)  # type: ignore[arg-type]
        provider.register()
        provider.register()
        self.assertEqual(
            app.singletons,
            [(ITestingEngine, TestingEngine)] * 2,
        )


class TestTestingProviderBoot(TestCase):
    """Test testing provider boot."""

    def setUp(self) -> None:
        """Replace the testing facade with a double before each scenario.

        Prevents the boot phase from pinning the real facade, which
        would require a fully booted application.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self._original_facade = provider_module.TestFacade
        self._facade = _StubFacade()
        provider_module.TestFacade = self._facade

    def tearDown(self) -> None:
        """Restore the original testing facade after each scenario.

        Guarantees that module level state is never leaked to the tests
        executed afterwards.

        Returns
        -------
        None
            Clean up the test fixture.
        """
        provider_module.TestFacade = self._original_facade

    async def testBootPinsTheFacade(self) -> None:
        """Pin the testing facade once the container is booted.

        Validates that the facade resolves the engine directly instead
        of deferring every attribute access.

        Returns
        -------
        None
            No return value.
        """
        await TestingProvider(_StubApp()).boot()  # type: ignore[arg-type]
        self.assertEqual(self._facade.pinned, 1)

    async def testBootPerformsNoBinding(self) -> None:
        """Leave the container untouched during the boot phase.

        Validates that bindings belong exclusively to the registration
        phase.

        Returns
        -------
        None
            Check the value of ``app.singletons`` against the expected result.
        """
        app = _StubApp()
        await TestingProvider(app).boot()  # type: ignore[arg-type]
        self.assertEqual(app.singletons, [])
