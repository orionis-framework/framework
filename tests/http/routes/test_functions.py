# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.http.routes.functions``."""

from __future__ import annotations
from abc import ABC, abstractmethod
from functools import partial
from types import FunctionType
from typing import TYPE_CHECKING
from orionis.http.middleware import BaseMiddleware
from orionis.http.routes.enums.route_types import RouteType
from orionis.http.routes.functions import (
    flatten_middleware,
    is_valid_handler,
    normalize_path,
    normalize_request_path,
    parse_action,
    strip_regex_anchors,
)
from orionis.http.routes.route_resolver import RouteResolver
from orionis.test import TestCase
from tests.http.routes.test_nested_routing import (
    ChildController,
    UserController,
    compile_router,
    make_router,
    route_handler,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from orionis.http.request import Request
    from orionis.http.responses import Response

# ---------------------------------------------------------------------------
# Helpers used across multiple tests
# ---------------------------------------------------------------------------


def _plain_handler() -> None:
    """Provide a synchronous route action fixture.

    Returns
    -------
    None
        No return value.
    """


async def _async_handler() -> None:
    """Provide an asynchronous route action fixture.

    Returns
    -------
    None
        No return value.
    """


class _InvokableCtrl:
    """Expose a controller instance callable as a route action."""

    def __call__(self) -> None:
        """Invoke the controller.

        Returns
        -------
        None
            No return value.
        """


class _CtrlWithMethod:
    """Provide ``index`` on the ``_CtrlWithMethod`` fixture."""

    def index(self) -> None:
        """Handle index action.

        Returns
        -------
        None
            No return value.
        """


class _CtrlNoCall:
    """Provide a controller that does not define __call__."""


class _NonCallableFunctionImpostor:
    """Appear function-like to inspection without supporting calls."""

    __class__ = FunctionType
    __name__ = "named"


class _StaticInvokableCtrl:
    """Expose a controller's static call method for route validation."""

    @staticmethod
    def __call__() -> None:
        """Provide an invokable controller with a static method.

        Returns
        -------
        None
            No return value.
        """


class _ClassInvokableCtrl:
    """Expose a class-bound call method for route validation."""

    @classmethod
    def __call__(cls) -> None:
        """Provide an invokable controller with a class method.

        Returns
        -------
        None
            No return value.
        """


class _AbstractInvokableCtrl(ABC):
    """Derive ``_AbstractInvokableCtrl`` from ``ABC``."""

    @abstractmethod
    def __call__(self) -> None:
        """Require a concrete invokable implementation.

        Returns
        -------
        None
            No return value.
        """


class _UnconstructedInvokableCtrl:
    """Reject controller construction or execution during validation."""

    def __init__(self) -> None:
        """Fail if validation tries to construct a controller.

        Returns
        -------
        None
            Raise ``AssertionError`` instead of returning a value.

        Raises
        ------
        AssertionError
            Always, because validation must not construct a controller.
        """
        error_msg = "Route validation must not construct controllers"
        raise AssertionError(error_msg)

    def __call__(self) -> None:
        """Fail if validation tries to execute an action.

        Returns
        -------
        None
            Raise ``AssertionError`` instead of returning a value.

        Raises
        ------
        AssertionError
            Always, because validation must not execute an action.
        """
        error_msg = "Route validation must not execute handlers"
        raise AssertionError(error_msg)


class _FailingHandlerDescriptor:
    """Raise when route validation looks up the handler descriptor."""

    def __get__(self, _instance: object, _owner: type | None = None) -> object:
        """Expose an unexpected failure while looking up the handler.

        Parameters
        ----------
        _instance : object
            Controller instance supplied to the descriptor.
        _owner : type | None
            Class that declares the handler.

        Returns
        -------
        object
            Handler value withheld when descriptor lookup fails.

        Raises
        ------
        RuntimeError
            Always, to distinguish lookup failures from invalid action forms.
        """
        error_msg = "Unexpected handler lookup failure"
        raise RuntimeError(error_msg)


class _CtrlWithFailingDescriptor:
    """Expose a route handler through a descriptor that raises."""

    index = _FailingHandlerDescriptor()


def _guard_handler() -> None:
    """Fail if validation tries to execute a function handler.

    Returns
    -------
    None
        Raise ``AssertionError`` instead of returning a value.

    Raises
    ------
    AssertionError
        Always, because validation must not execute an action.
    """
    error_msg = "Route validation must not execute handlers"
    raise AssertionError(error_msg)


class _ConcreteMiddleware(BaseMiddleware):
    """Implement ``BaseMiddleware`` with ``handle``."""

    async def handle(
        self,
        _request: Request,
        call_next: Callable[[], Awaitable[Response]],
    ) -> Response:
        """Pass through to the next handler.

        Parameters
        ----------
        _request : Request
            Request passed through the middleware.
        call_next : Callable[[], Awaitable[Response]]
            Continuation for the next middleware or route handler.

        Returns
        -------
        Response
            Response produced by the downstream handler.
        """
        return await call_next()


# ---------------------------------------------------------------------------
# normalize_path
# ---------------------------------------------------------------------------


class TestNormalizePath(TestCase):
    """Test the normalize_path route utility."""

    def testSimplePathUnchanged(self) -> None:
        """Verify that an already-canonical path is returned unchanged.

        Confirms that '/users/me' passes through without modification.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_path("/users/me"), "/users/me")

    def testLeadingSlashAdded(self) -> None:
        """Verify that a leading slash is prepended when absent.

        Confirms that 'users' becomes '/users'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_path("users"), "/users")

    def testTrailingSlashRemoved(self) -> None:
        """Verify that a trailing slash is stripped from non-root paths.

        Confirms that '/users/' becomes '/users'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_path("/users/"), "/users")

    def testRootPathPreserved(self) -> None:
        """Verify that the root path '/' is returned unchanged.

        Confirms that rstrip does not produce an empty string for root.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_path("/"), "/")

    def testConsecutiveSlashesCollapsed(self) -> None:
        """Verify that consecutive slashes are collapsed to one.

        Confirms that '//users//me/' is normalised to '/users/me'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_path("//users//me/"), "/users/me")

    def testLeadingWhitespaceStripped(self) -> None:
        """Verify that leading and trailing whitespace is removed.

        Confirms that '  /users  ' is normalised to '/users'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_path("  /users  "), "/users")

    def testDeepNestedPath(self) -> None:
        """Verify that deep nested paths are normalised correctly.

        Confirms a multi-segment path with no abnormalities passes
        through unchanged.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_path("/a/b/c/d"), "/a/b/c/d")


# ---------------------------------------------------------------------------
# normalizeRequestPath
# ---------------------------------------------------------------------------


class TestNormalizeRequestPath(TestCase):
    """Test the normalizeRequestPath utility."""

    def testEmptyStringBecomesRoot(self) -> None:
        """Verify that an empty input becomes '/'.

        Confirms the fast path for missing path values.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_request_path(""), "/")

    def testRootPreserved(self) -> None:
        """Verify that '/' is returned unchanged.

        Confirms the root path is not mutated.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_request_path("/"), "/")

    def testLeadingSlashAdded(self) -> None:
        """Verify that a leading slash is prepended when absent.

        Confirms that 'users/me' becomes '/users/me'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_request_path("users/me"), "/users/me")

    def testTrailingSlashRemoved(self) -> None:
        """Verify that a trailing slash is stripped from non-root paths.

        Confirms that '/users/' becomes '/users'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_request_path("/users/"), "/users")

    def testNonRootSingleSegment(self) -> None:
        """Verify that a single-segment path without trailing slash is preserved.

        Confirms that '/ping' is returned unchanged.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(normalize_request_path("/ping"), "/ping")


# ---------------------------------------------------------------------------
# stripRegexAnchors
# ---------------------------------------------------------------------------


class TestStripRegexAnchors(TestCase):
    """Test the stripRegexAnchors utility."""

    def testBothAnchorsRemoved(self) -> None:
        """Verify that both '^' and '$' anchors are stripped.

        Confirms that '^/users$' becomes '/users'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(strip_regex_anchors("^/users$"), "/users")

    def testOnlyStartAnchorRemoved(self) -> None:
        """Verify that only '^' is stripped when '$' is absent.

        Confirms that '^/users' becomes '/users'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(strip_regex_anchors("^/users"), "/users")

    def testOnlyEndAnchorRemoved(self) -> None:
        """Verify that only '$' is stripped when '^' is absent.

        Confirms that '/users$' becomes '/users'.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(strip_regex_anchors("/users$"), "/users")

    def testNoAnchorsUnchanged(self) -> None:
        """Verify that a pattern without anchors is returned unchanged.

        Confirms that '/users' is not modified.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(strip_regex_anchors("/users"), "/users")

    def testEmptyStringUnchanged(self) -> None:
        """Verify that an empty string is returned unchanged.

        Confirms the guard conditions handle empty input without error.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(strip_regex_anchors(""), "")


# ---------------------------------------------------------------------------
# flattenMiddleware
# ---------------------------------------------------------------------------


class TestFlattenMiddleware(TestCase):
    """Test the flattenMiddleware utility."""

    def testSingleClassPassed(self) -> None:
        """Verify that a single middleware class is returned as a one-item list.

        Confirms the simplest usage with a lone class argument.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        result = flatten_middleware(_ConcreteMiddleware)
        self.assertEqual(result, [_ConcreteMiddleware])

    def testMultipleClassesPassed(self) -> None:
        """Verify that multiple middleware classes are returned in order.

        Confirms that positional arguments are preserved in insertion order.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """

        class _MW2(BaseMiddleware):
            """Implement ``BaseMiddleware`` with ``handle``."""

            async def handle(
                self,
                _request: Request,
                call_next: Callable[[], Awaitable[Response]],
            ) -> Response:
                """Forward execution to the next handler.

                Parameters
                ----------
                _request : Request
                    Request passed through the middleware.
                call_next : Callable[[], Awaitable[Response]]
                    Continuation for the next middleware or route handler.

                Returns
                -------
                Response
                    Response produced downstream.
                """
                return await call_next()

        result = flatten_middleware(_ConcreteMiddleware, _MW2)
        self.assertEqual(result, [_ConcreteMiddleware, _MW2])

    def testListWrappedMiddleware(self) -> None:
        """Verify that a list-wrapped middleware class is flattened.

        Confirms that passing [MiddlewareClass] is equivalent to passing
        MiddlewareClass directly.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        result = flatten_middleware([_ConcreteMiddleware])
        self.assertEqual(result, [_ConcreteMiddleware])

    def testTupleWrappedMiddleware(self) -> None:
        """Verify that a tuple-wrapped middleware class is flattened.

        Confirms that passing (MiddlewareClass,) is accepted.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        result = flatten_middleware((_ConcreteMiddleware,))
        self.assertEqual(result, [_ConcreteMiddleware])

    def testSetWrappedMiddleware(self) -> None:
        """Verify that a set-wrapped single middleware class is flattened.

        Confirms that set containers are accepted and produce a one-item
        list when only one class is present.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        result = flatten_middleware({_ConcreteMiddleware})
        self.assertEqual(result, [_ConcreteMiddleware])

    def testFrozensetWrappedMiddleware(self) -> None:
        """Verify that a frozenset-wrapped middleware class is flattened.

        Confirms that frozenset containers are supported.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        result = flatten_middleware(frozenset({_ConcreteMiddleware}))
        self.assertEqual(result, [_ConcreteMiddleware])

    def testNonMiddlewareRaisesTypeError(self) -> None:
        """Verify that a non-BaseMiddleware class raises TypeError.

        Confirms that invalid entries are rejected with the correct
        exception type.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(TypeError):
            flatten_middleware(object)  # type: ignore[arg-type]

    def testNonClassRaisesTypeError(self) -> None:
        """Verify that a non-class callable raises TypeError.

        Confirms that passing a function instead of a class is rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(TypeError):
            flatten_middleware(_plain_handler)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# isValidHandler
# ---------------------------------------------------------------------------


class TestIsValidHandler(TestCase):
    """Test the isValidHandler utility."""

    def testPlainFunctionIsValid(self) -> None:
        """Verify that a named plain function is a valid handler.

        Confirms that ordinary def functions return True.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertTrue(is_valid_handler(_plain_handler))

    def testAsyncFunctionIsValid(self) -> None:
        """Verify that an async function is a valid handler.

        Confirms that coroutine functions pass the callable check.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertTrue(is_valid_handler(_async_handler))

    def testLambdaIsInvalid(self) -> None:
        """Verify that a lambda is rejected as a handler.

        Confirms that anonymous lambdas return False.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertFalse(is_valid_handler(lambda: None))

    def testNonCallableIsInvalid(self) -> None:
        """Verify that a non-callable value is rejected.

        Confirms that integers and other non-callables return False.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertFalse(is_valid_handler(42))

    def testCoroutineObjectIsInvalid(self) -> None:
        """Verify that a coroutine instance (not function) is rejected.

        Confirms that coroutine objects are rejected while coroutine
        functions remain supported.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        coro = _async_handler()
        try:
            self.assertFalse(is_valid_handler(coro))
        finally:
            coro.close()

    def testCallableInstanceIsInvalid(self) -> None:
        """Reject an invokable class instance as a route handler.

        Require the controller class so the parser can describe its action.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertFalse(is_valid_handler(_InvokableCtrl()))

    def testPredicateAcceptsParsedFormsWithoutExecutingThem(self) -> None:
        """Accept function, invokable and pair forms without calling user code.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        cases = (
            (_plain_handler, _plain_handler, None),
            (_async_handler, _async_handler, None),
            (_guard_handler, _guard_handler, None),
            (_InvokableCtrl, _InvokableCtrl, None),
            (ChildController, ChildController, None),
            (_StaticInvokableCtrl, _StaticInvokableCtrl, None),
            (_ClassInvokableCtrl, _ClassInvokableCtrl, None),
            (_UnconstructedInvokableCtrl, _UnconstructedInvokableCtrl, None),
            ([_CtrlWithMethod, "index"], _CtrlWithMethod, "index"),
            ((_CtrlWithMethod, "index"), _CtrlWithMethod, "index"),
        )
        for action, expected_handler, expected_method in cases:
            self.assertTrue(is_valid_handler(action), msg=repr(action))
            handler, method = parse_action(action)
            self.assertIs(handler, expected_handler)
            self.assertEqual(method, expected_method)

    def testRejectedActionsAgreeAndDoNotRegisterRoutesOrFallbacks(self) -> None:
        """Reject unsupported forms consistently before any router registration.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        coroutine = _async_handler()
        try:
            cases = (
                (_CtrlNoCall, TypeError),
                (_AbstractInvokableCtrl, TypeError),
                (_InvokableCtrl(), TypeError),
                (_NonCallableFunctionImpostor(), TypeError),
                (_CtrlWithMethod().index, TypeError),
                (len, TypeError),
                (partial(_plain_handler), TypeError),
                (lambda: None, TypeError),
                (coroutine, TypeError),
                (None, TypeError),
                ([], ValueError),
                ((_CtrlWithMethod,), ValueError),
                ([_CtrlWithMethod, "index", "extra"], ValueError),
                (["not_a_class", "index"], TypeError),
                ((_CtrlWithMethod, 99), TypeError),
                ([_CtrlWithMethod, "missing"], ValueError),
            )
            for action, error_type in cases:
                self.assertFalse(is_valid_handler(action), msg=repr(action))
                with self.assertRaises(error_type):
                    parse_action(action)
                router = make_router()
                original = router.export()
                # None creates a pending route, rather than a ready handler.
                if action is not None:
                    with self.assertRaises(error_type):
                        router.get("/rejected", action)
                    self.assertEqual(router.export(), original)
                with self.assertRaises(error_type):
                    router.fallback(action)
                self.assertEqual(router.export(), original)
                router.fallback(route_handler)
                self.assertEqual(
                    router.export()["fallback"],
                    (None, route_handler),
                )
        finally:
            coroutine.close()

    def testAcceptedActionsRegisterCompileAndResolve(self) -> None:
        """Use accepted importable functions, controllers and pairs in the router.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        cases = (
            (route_handler, RouteType.FUNCTION, (None, route_handler)),
            (UserController, RouteType.INVOKABLE, (UserController, "__call__")),
            (
                [UserController, "index"],
                RouteType.CONTROLLER,
                (UserController, "index"),
            ),
            (
                (UserController, "index"),
                RouteType.CONTROLLER,
                (UserController, "index"),
            ),
        )
        for action, expected_type, expected_fallback in cases:
            self.assertTrue(is_valid_handler(action), msg=repr(action))
            router = make_router()
            router.get("/accepted", action).name("accepted")
            router.fallback(action)
            self.assertEqual(router.export()["fallback"], expected_fallback)
            resolved = RouteResolver(compile_router(router)).resolve(
                "GET",
                "/accepted",
            )
            self.assertEqual(resolved.route.type, expected_type)
            self.assertEqual(resolved.route.name, "accepted")

    def testUnexpectedHandlerLookupErrorsPropagate(self) -> None:
        """Keep unexpected descriptor failures visible through both validators.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for validate in (is_valid_handler, parse_action):
            with self.assertRaisesRegex(RuntimeError, "Unexpected handler lookup"):
                validate([_CtrlWithFailingDescriptor, "index"])


# ---------------------------------------------------------------------------
# parseAction
# ---------------------------------------------------------------------------


class TestParseAction(TestCase):
    """Test the parseAction route-action parser."""

    def testParsePlainFunction(self) -> None:
        """Verify that a plain function is parsed to (function, None).

        Confirms the two-tuple returned for the function branch.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        handler, method = parse_action(_plain_handler)
        self.assertIs(handler, _plain_handler)
        self.assertIsNone(method)

    def testParseInvokableClass(self) -> None:
        """Verify that an invokable class is parsed to (class, None).

        Confirms that a class defining __call__ is accepted and returned
        in the first tuple position.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        handler, method = parse_action(_InvokableCtrl)
        self.assertIs(handler, _InvokableCtrl)
        self.assertIsNone(method)

    def testParseControllerList(self) -> None:
        """Verify that a [Controller, 'method'] list is parsed correctly.

        Confirms the two-tuple returns the class and method string.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        ctrl, method = parse_action([_CtrlWithMethod, "index"])
        self.assertIs(ctrl, _CtrlWithMethod)
        self.assertEqual(method, "index")

    def testNonInvokableClassRaisesTypeError(self) -> None:
        """Verify that a bare class without __call__ raises TypeError.

        Confirms the guard for classes that lack an __call__ definition.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(TypeError):
            parse_action(_CtrlNoCall)

    def testListWithWrongLengthRaisesValueError(self) -> None:
        """Verify that a list with more or fewer than two elements raises ValueError.

        Confirms that only exactly [Controller, 'method'] is accepted.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(ValueError):
            parse_action([_CtrlWithMethod])

        with self.assertRaises(ValueError):
            parse_action([_CtrlWithMethod, "index", "extra"])

    def testListWithNonClassFirstElementRaisesTypeError(self) -> None:
        """Verify that a non-class first element raises TypeError.

        Confirms that the first list element must be a concrete class.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(TypeError):
            parse_action(["not_a_class", "index"])

    def testListWithNonStringSecondElementRaisesTypeError(self) -> None:
        """Verify that a non-string second element raises TypeError.

        Confirms that the second list element must be a string method name.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(TypeError):
            parse_action([_CtrlWithMethod, 99])

    def testListWithMissingMethodRaisesValueError(self) -> None:
        """Verify that specifying a missing method name raises ValueError.

        Confirms that the parser validates the method exists on the class.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(ValueError):
            parse_action([_CtrlWithMethod, "nonexistent_method"])

    def testLambdaRaisesTypeError(self) -> None:
        """Verify that a lambda raises TypeError.

        Confirms that lambdas are rejected as invalid action types.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(TypeError):
            parse_action(lambda: None)

    def testAsyncFunctionIsAccepted(self) -> None:
        """Verify that an async function is a valid action.

        Confirms that coroutine functions are parsed to (function, None).

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        handler, method = parse_action(_async_handler)
        self.assertIs(handler, _async_handler)
        self.assertIsNone(method)

    def testNonCallableRaisesTypeError(self) -> None:
        """Verify that a non-callable non-list value raises TypeError.

        Confirms that arbitrary objects are rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with self.assertRaises(TypeError):
            parse_action(12345)
