# ruff: noqa: PT009, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.hashing.provider``."""

import inspect
from unittest.mock import patch
from orionis.container.providers.deferrable_provider import DeferrableProvider
from orionis.container.providers.service_provider import ServiceProvider
from orionis.foundation.core_providers import CORE_PROVIDERS
from orionis.hashing import provider as provider_module
from orionis.hashing.contracts.hash_manager import IHashManager
from orionis.hashing.hash_manager import HashManager
from orionis.hashing.provider import HashProvider
from orionis.support.facades.hash import Hash
from orionis.test import TestCase

# Cheap cost parameters keeping the facade round trip fast.
_CHEAP_COSTS: dict[str, int] = {"rounds": 1, "memory": 8, "threads": 1}


class _StubApp:
    """Provide an application double capturing every binding it receives."""

    __slots__ = ("singletons",)

    def __init__(self) -> None:
        """Initialise the list of recorded bindings.

        Returns
        -------
        None
            No return value.
        """
        self.singletons: list[tuple[object, object]] = []

    def singleton(self, abstract: object, concrete: object) -> None:
        """Record a singleton binding.

        Parameters
        ----------
        abstract : object
            Contract used as the binding key.
        concrete : object
            Implementation bound to the contract.

        Returns
        -------
        None
            No return value.
        """
        self.singletons.append((abstract, concrete))


class _StubHashFacade:
    """Provide a facade double counting how many times it was pinned."""

    __slots__ = ("pinned",)

    def __init__(self) -> None:
        """Initialise the pin counter.

        Returns
        -------
        None
            No return value.
        """
        self.pinned = 0

    async def pin(self) -> None:
        """Count a pin invocation.

        Returns
        -------
        None
            No return value.
        """
        self.pinned += 1


class TestHashProviderDefinition(TestCase):
    """Test hash provider definition."""

    def testInheritsTheServiceProviderBase(self) -> None:
        """Extend the base ServiceProvider class.

        Validates the provider class hierarchy.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(issubclass(HashProvider, ServiceProvider))

    def testIsNotDeferred(self) -> None:
        """Stay out of the deferred provider mechanism.

        Validates the requirement imposed by the members that stay
        synchronous: a deferred provider would leave the Hash facade
        unpinned, so the first call of a synchronous consumer would
        receive a dispatcher instead of a value.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(issubclass(HashProvider, DeferrableProvider))

    def testIsRegisteredAsACoreProvider(self) -> None:
        """Ship with the core providers booted by the framework.

        Validates that IHashManager is bound without the application
        having to register anything by hand.

        Returns
        -------
        None
            No return value.
        """
        self.assertIn(HashProvider, CORE_PROVIDERS)

    def testStoresTheApplicationReference(self) -> None:
        """Keep the container passed to the constructor.

        Validates the container the provider binds services into.

        Returns
        -------
        None
            No return value.
        """
        app = _StubApp()
        self.assertIs(HashProvider(app).app, app)  # type: ignore[arg-type]

    def testBootIsDeclaredAsynchronous(self) -> None:
        """Declare the boot phase as an asynchronous method.

        Validates that boot can await the facade pinning.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(inspect.iscoroutinefunction(HashProvider.boot))


class TestHashProviderRegister(TestCase):
    """Test hash provider register."""

    def testRegisterBindsTheManagerAsASingleton(self) -> None:
        """Bind IHashManager to the concrete HashManager implementation.

        Validates the contract resolved by the Hash facade.

        Returns
        -------
        None
            No return value.
        """
        app = _StubApp()
        HashProvider(app).register()  # type: ignore[arg-type]
        self.assertEqual(app.singletons, [(IHashManager, HashManager)])


class TestHashProviderBoot(TestCase):
    """Test hash provider boot."""

    def setUp(self) -> None:
        """Replace the Hash facade with a double before each test.

        Prevents the boot phase from pinning the real facade, which would
        require a fully booted application.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._facade = _StubHashFacade()
        self.enterContext(patch.object(provider_module, "HashFacade", self._facade))
        self._app = _StubApp()

    async def testBootPinsTheHashFacade(self) -> None:
        """Pin the Hash facade once the services are registered.

        Validates that facade access skips container resolution.

        Returns
        -------
        None
            No return value.
        """
        await HashProvider(self._app).boot()  # type: ignore[arg-type]
        self.assertEqual(self._facade.pinned, 1)

    async def testBootRegistersNoAdditionalBinding(self) -> None:
        """Keep the boot phase free of container registrations.

        Validates the separation between register() and boot().

        Returns
        -------
        None
            No return value.
        """
        await HashProvider(self._app).boot()  # type: ignore[arg-type]
        self.assertEqual(self._app.singletons, [])


class TestHashFacade(TestCase):
    """Test hash facade."""

    def testAccessorIsTheManagerContract(self) -> None:
        """Resolve the hashing manager contract from the container.

        Validates the accessor the facade metaclass relies on.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(Hash.getFacadeAccessor(), IHashManager)

    async def testResolvesTheRegisteredManager(self) -> None:
        """Resolve the manager bound by the provider.

        Validates that the booted application exposes the service.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(await Hash.resolve(), HashManager)

    def testIsPinnedAfterTheApplicationBoots(self) -> None:
        """Expose a pinned instance once the application has booted.

        Validates the wiring that keeps facade access free of container
        resolution.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(Hash._pinned_instance, HashManager)

    async def testHashesAndVerifiesThroughThePinnedFacade(self) -> None:
        """Hash and verify a value through the pinned facade.

        Validates the awaited API application code depends on.

        Returns
        -------
        None
            No return value.
        """
        hashed = await Hash.make("my-secret-password", **_CHEAP_COSTS)
        self.assertIsInstance(hashed, str)
        self.assertTrue(await Hash.check("my-secret-password", hashed))
        self.assertFalse(await Hash.check("other-password", hashed))
