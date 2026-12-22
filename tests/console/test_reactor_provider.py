# ruff: noqa: PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.console.reactor_provider``."""

import inspect
from orionis.console import reactor_provider as provider_module
from orionis.console.core.contracts.reactor import IReactor
from orionis.console.core.reactor import Reactor
from orionis.console.reactor_provider import ReactorProvider
from orionis.container.providers.deferrable_provider import DeferrableProvider
from orionis.container.providers.service_provider import ServiceProvider
from orionis.foundation.core_providers import CORE_PROVIDERS
from orionis.support.facades.reactor import Reactor as ReactorFacade
from orionis.test import TestCase

# Alias shared by the container binding and the facade accessor.
_REACTOR_ALIAS = "x-orionis-IReactor"


class _StubApp:
    """Provide an application double capturing every binding it receives."""

    __slots__ = ("singletons",)

    def __init__(self) -> None:
        """
        Initialise the list of recorded bindings.

        Returns
        -------
        None
            Initialize ``singletons`` on the instance.
        """
        self.singletons: list[tuple[object, object, str | None]] = []

    def singleton(
        self,
        abstract: object,
        concrete: object,
        alias: str | None = None,
    ) -> None:
        """
        Record a singleton binding.

        Parameters
        ----------
        abstract : object
            Contract used as the binding key.
        concrete : object
            Implementation bound to the contract.
        alias : str or None, optional
            Alternative key the binding is also reachable through.

        Returns
        -------
        None
            Record the result in ``self.singletons``.
        """
        self.singletons.append((abstract, concrete, alias))


class _StubReactorFacade:
    """Provide a facade double counting how many times it was pinned."""

    __slots__ = ("pinned",)

    def __init__(self) -> None:
        """
        Initialise the pin counter.

        Returns
        -------
        None
            Initialize ``pinned`` on the instance.
        """
        self.pinned = 0

    async def pin(self) -> None:
        """
        Count a pin invocation.

        Returns
        -------
        None
            Update ``pinned`` on the test double.
        """
        self.pinned += 1


class TestReactorProviderDefinition(TestCase):
    """Test reactor provider definition."""

    def testInheritsTheServiceProviderBase(self) -> None:
        """Extend the base ServiceProvider class.

        Validates the provider class hierarchy.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertTrue(issubclass(ReactorProvider, ServiceProvider))

    def testIsNotDeferred(self) -> None:
        """Stay out of the deferred provider mechanism.

        Validates that the reactor is available as soon as the application
        boots, which is what the CLI entry point expects.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertFalse(issubclass(ReactorProvider, DeferrableProvider))

    def testIsRegisteredAsACoreProvider(self) -> None:
        """Ship with the core providers booted by the framework.

        Validates that IReactor is bound without the application having to
        register anything by hand.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertIn(ReactorProvider, CORE_PROVIDERS)

    def testStoresTheApplicationReference(self) -> None:
        """Keep the container passed to the constructor.

        Validates the container the provider binds services into.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        app = _StubApp()
        self.assertIs(ReactorProvider(app).app, app)  # type: ignore[arg-type]

    def testBootIsDeclaredAsynchronous(self) -> None:
        """Declare the boot phase as an asynchronous method.

        Validates that boot can await the facade pinning.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertTrue(inspect.iscoroutinefunction(ReactorProvider.boot))


class TestReactorProviderRegister(TestCase):
    """Test reactor provider register."""

    def testBindsTheReactorContractAsASingleton(self) -> None:
        """Bind IReactor to the concrete Reactor implementation.

        Validates the single binding declared by the provider, including
        the alias used to reach it.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        app = _StubApp()

        ReactorProvider(app).register()  # type: ignore[arg-type]

        self.assertEqual(app.singletons, [(IReactor, Reactor, _REACTOR_ALIAS)])

    def testRegisteredAliasMatchesTheFacadeAccessor(self) -> None:
        """Register the alias the Reactor facade resolves.

        Validates that the facade and the binding cannot drift apart.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(ReactorFacade.getFacadeAccessor(), _REACTOR_ALIAS)


class TestReactorProviderBoot(TestCase):
    """Test reactor provider boot."""

    def setUp(self) -> None:
        """Replace the Reactor facade with a double before each test.

        Prevents the boot phase from pinning the real facade, which would
        require a fully booted application.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self._original_facade = provider_module.ReactorFacade
        self._facade = _StubReactorFacade()
        provider_module.ReactorFacade = self._facade
        self._app = _StubApp()

    def tearDown(self) -> None:
        """Restore the original Reactor facade after each test.

        Guarantees that module level state never leaks between tests.

        Returns
        -------
        None
            Clean up the test fixture.
        """
        provider_module.ReactorFacade = self._original_facade

    async def testBootPinsTheReactorFacade(self) -> None:
        """Pin the Reactor facade once the services are registered.

        Validates that facade access skips container resolution.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        await ReactorProvider(self._app).boot()  # type: ignore[arg-type]

        self.assertEqual(self._facade.pinned, 1)

    async def testBootRegistersNoAdditionalBinding(self) -> None:
        """Keep the boot phase free of container registrations.

        Validates the separation between register() and boot().

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        await ReactorProvider(self._app).boot()  # type: ignore[arg-type]

        self.assertEqual(self._app.singletons, [])
