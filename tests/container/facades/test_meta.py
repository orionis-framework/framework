# ruff: noqa: N815, PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# The application double exposes the isBooted protocol attribute.
"""Exercise ``orionis.container.facades.meta``."""

from __future__ import annotations
import inspect
from unittest.mock import patch
from orionis.container.facades.facade import Facade
from orionis.container.facades.meta import FacadeMeta
from orionis.test import TestCase

# ---------------------------------------------------------------------------
# Module-level doubles
# ---------------------------------------------------------------------------

_CONTEXT_VALUE = "ctx-value"
_SERVICE_VERSION = "1.0.0"


class _DummyAsyncContext:
    """Provide a minimal async context manager returned by a proxied method."""

    def __init__(self, value: str) -> None:
        """Store the value yielded when the context is entered.

        Parameters
        ----------
        value : str
            Value exposed on entering the asynchronous context.

        Returns
        -------
        None
            No return value.
        """
        self.value = value
        self.exited = False

    async def __aenter__(self) -> str:
        """Return the fixed value carried by this context.

        Returns
        -------
        str
            The string provided when the asynchronous context was created.
        """
        return self.value

    async def __aexit__(
        self,
        exc_type: object,
        exc: object,
        tb: object,
    ) -> bool:
        """Record that the context was exited and never suppress errors.

        Parameters
        ----------
        exc_type : object
            Exception type supplied when leaving the context.
        exc : object
            Exception raised inside the context, if any.
        tb : object
            Traceback associated with the exception.

        Returns
        -------
        bool
            False so exceptions propagate out of the context.
        """
        self.exited = True
        return False


class _DummyService:
    """Provide a lightweight service used as a stand-in for metaclass tests."""

    version: str = _SERVICE_VERSION

    def greet(self) -> str:
        """Return a greeting string.

        Returns
        -------
        str
            The greeting ``hello`` from the dummy service.
        """
        return "hello"

    def add(self, a: int, b: int) -> int:
        """Return the sum of two integers.

        Parameters
        ----------
        a : int
            First integer operand.
        b : int
            Second integer operand.

        Returns
        -------
        int
            The sum of the two supplied integers.
        """
        return a + b

    async def fetch(self) -> str:
        """Return a value from an asynchronous service method.

        Returns
        -------
        str
            The marker ``awaited`` from the asynchronous service call.
        """
        return "awaited"

    def openContext(self) -> _DummyAsyncContext:
        """Return an async context manager carrying a fixed value.

        Returns
        -------
        _DummyAsyncContext
            A context manager that exposes the preset string on entry.
        """
        return _DummyAsyncContext(_CONTEXT_VALUE)


class _MetaFacade(Facade):
    """Provide a facade subclass used to exercise the metaclass attribute routing."""

    @classmethod
    def getFacadeAccessor(cls) -> str:
        """Return the service key for this facade.

        Returns
        -------
        str
            The container key ``dummy_service``.
        """
        return "dummy_service"


class _BootedApp:
    """Fake booted application whose make() always returns a _DummyService."""

    isBooted: bool = True

    async def make(
        self,
        _key: object,
        *_args: object,
        **_kwargs: object,
    ) -> _DummyService:
        """Return a fresh _DummyService regardless of the requested key.

        Parameters
        ----------
        _key : object
            Service key supplied to the resolver.
        *_args : object
            Arguments passed to the wrapped callable.
        **_kwargs : object
            Arguments passed to the wrapped callable.

        Returns
        -------
        _DummyService
            A new dummy service independent of the requested key.
        """
        return _DummyService()


class _FacadeStateTestCase(TestCase):
    """Provide a base case installing the facade class state around each test.

    Subclasses declare the desired state through class attributes so that no
    test body has to mutate the shared facade globals itself.
    """

    application_double: type | None = None
    pin_service: bool = False

    def setUp(self) -> None:
        """Install isolated facade state and restore the previous class attributes.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        super().setUp()
        double = self.application_double
        self.enterContext(
            patch.object(
                _MetaFacade,
                "_application",
                None if double is None else double(),
            ),
        )
        self.enterContext(
            patch.object(
                _MetaFacade,
                "_pinned_instance",
                _DummyService() if self.pin_service else None,
            ),
        )


# ===========================================================================
# Metaclass wiring
# ===========================================================================


class TestFacadeMetaWiring(_FacadeStateTestCase):
    """Test facade meta wiring."""

    def testFacadeUsesFacadeMetaAsMetaclass(self) -> None:
        """
        Use FacadeMeta as the metaclass of Facade and of its subclasses.

        Validates the wiring that keeps attribute routing through
        ``__getattr__`` active on every facade.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(Facade, FacadeMeta)
        self.assertIsInstance(_MetaFacade, FacadeMeta)


# ===========================================================================
# Pinned attribute routing
# ===========================================================================


class TestFacadeMetaPinnedAccess(_FacadeStateTestCase):
    """Test facade meta pinned access."""

    pin_service = True

    def testAttributeAccessRoutesToThePinnedInstance(self) -> None:
        """
        Forward attribute access straight to the pinned service instance.

        Both callables and plain attributes must be returned as-is, with no
        dispatcher wrapping and no container resolution.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(_MetaFacade.greet(), "hello")
        self.assertEqual(_MetaFacade.add(3, 4), 7)
        self.assertEqual(_MetaFacade.version, _SERVICE_VERSION)

    def testMissingAttributeOnPinnedInstanceRaisesAttributeError(self) -> None:
        """
        Raise AttributeError for a missing attribute on a pinned facade.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(AttributeError):
            _ = _MetaFacade.does_not_exist


# ===========================================================================
# Deferred dispatcher construction
# ===========================================================================


class TestFacadeMetaDispatcherConstruction(_FacadeStateTestCase):
    """Test facade meta dispatcher construction."""

    def testUnpinnedAccessReturnsADeferredDispatcher(self) -> None:
        """
        Return a synchronous dispatcher when no instance is pinned.

        Calling the dispatcher builds a deferred object that resolves the
        service only once it is awaited or entered as a context manager.

        Returns
        -------
        None
            No return value.
        """
        dispatcher = _MetaFacade.greet

        self.assertTrue(callable(dispatcher))
        self.assertFalse(inspect.iscoroutinefunction(dispatcher))

        deferred = dispatcher()
        self.assertTrue(hasattr(deferred, "__await__"))
        self.assertTrue(hasattr(deferred, "__aenter__"))
        self.assertTrue(hasattr(deferred, "__aexit__"))

    def testDispatcherIsCachedPerAttributeName(self) -> None:
        """
        Cache one dispatcher per attribute name on the facade class.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(_MetaFacade.greet, _MetaFacade.greet)
        self.assertIsNot(_MetaFacade.greet, _MetaFacade.add)


# ===========================================================================
# Deferred dispatcher resolution
# ===========================================================================


class TestFacadeMetaDispatcherResolution(_FacadeStateTestCase):
    """Test facade meta dispatcher resolution."""

    application_double = _BootedApp

    async def testAwaitingTheDispatcherCallsTheResolvedMethod(self) -> None:
        """
        Resolve the service and return the call result when awaited.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(await _MetaFacade.greet(), "hello")

    async def testAwaitingTheDispatcherForwardsCallArguments(self) -> None:
        """
        Forward positional arguments to the resolved service method.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(await _MetaFacade.add(2, 5), 7)

    async def testAwaitingTheDispatcherAwaitsAsynchronousResults(self) -> None:
        """
        Await the coroutine returned by an asynchronous service method.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(await _MetaFacade.fetch(), "awaited")

    async def testAwaitingTheDispatcherReturnsNonCallableAttributes(
        self,
    ) -> None:
        """
        Return the plain attribute value when the target is not callable.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(await _MetaFacade.version(), _SERVICE_VERSION)

    async def testDispatcherSupportsAsyncWith(self) -> None:
        """
        Enter and exit an async context manager through an unpinned facade.

        Returns
        -------
        None
            No return value.
        """
        context = _DummyAsyncContext(_CONTEXT_VALUE)
        with patch.object(_DummyService, "openContext", return_value=context):
            async with _MetaFacade.openContext() as value:
                self.assertEqual(value, _CONTEXT_VALUE)
                self.assertFalse(context.exited)
        self.assertTrue(context.exited)
