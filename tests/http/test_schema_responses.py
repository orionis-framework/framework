# ruff: noqa: PT009, PT027, TC001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep runtime reflection annotations and intentionally deferred imports.
"""Exercise schema responses."""

import asyncio
from dataclasses import replace
from typing import ClassVar, get_type_hints
import msgspec
from orionis.background.task import BackgroundTask
from orionis.container.context.manager import ScopeManager
from orionis.http import Request, response as factory
from orionis.http.enums.status import HTTPStatus
from orionis.http.exceptions.response_validation import ResponseValidationException
from orionis.http.responses import JSONResponse, Response
from orionis.schemas.constraints import GreaterThanOrEqual
from orionis.schemas.exceptions.validation import ValidationException
from orionis.schemas.fields import Field
from orionis.schemas.rule import Rule
from orionis.schemas.schema import Schema
from orionis.schemas.validator import Schema as Validator
from orionis.test import TestCase
from tests.http.test_kernel import (
    _StubRsgiProtocol,
    _StubRsgiScope,
    boot_kernel,
    dispatch,
    make_request_double,
    make_route,
)
from tests.http.test_support import replace_attribute


class _Ready(Rule):
    """Record asynchronous business validation of an output field."""

    __code__ = "ready"
    __message__ = "State must be ready."
    calls: ClassVar[list[object]] = []

    async def enforce(self, _field: str, value: object, _instance: object) -> bool:
        """
        Record the output value after yielding to the event loop.

        Parameters
        ----------
        _field : str
            Unused field name.
        value : object
            Output value to record and check.
        _instance : object
            Unused schema instance.

        Returns
        -------
        bool
            Whether the recorded value equals ``"ready"``.
        """
        await asyncio.sleep(0)
        self.calls.append(value)
        return value == "ready"


class _Output(Schema):
    """Declare ``quantity`` and ``state`` as schema fields."""

    quantity: Field[int, GreaterThanOrEqual(1)]
    state: Field[str, _Ready()] = "ready"


class _NestedOutput(Schema):
    """Declare ``items`` as a schema field."""

    items: list[_Output]


class _OutputController:
    """Return an output contract from an ordinary controller method."""

    def show(self) -> _Output:
        """
        Produce a valid schema for automatic output validation.

        Returns
        -------
        _Output
            Schema with a positive quantity and the default ready state.
        """
        return _Output(quantity=2)


def invalid_constraint() -> _Output:
    """
    Construct an output that violates its native quantity constraint.

    Returns
    -------
    _Output
        Schema containing a quantity of zero.
    """
    return _Output(quantity=0)


def invalid_type() -> _Output:
    """
    Construct an output that violates its declared quantity type.

    Returns
    -------
    _Output
        Schema containing a string in the integer field.
    """
    return _Output(quantity="bad")


def invalid_rule() -> object:
    """
    Return a schema whose state fails its asynchronous rule.

    Returns
    -------
    _Output
        Schema containing the rejected pending state.
    """
    return _Output(quantity=2, state="pending")


def mutated_nested() -> _NestedOutput:
    """
    Return a nested schema mutated after construction.

    Returns
    -------
    _NestedOutput
        Container holding a child with an invalid quantity.
    """
    item = _Output(quantity=2)
    item.quantity = 0
    return _NestedOutput(items=[item])


def annotated_mapping() -> _Output:
    """
    Return a mapping to test validation based on the runtime value.

    Returns
    -------
    dict[str, str]
        Mapping deliberately incompatible with the return annotation.
    """
    return {"quantity": "unvalidated"}


def explicit_response() -> Response:
    """
    Wrap an invalid schema in an explicit JSON response.

    Returns
    -------
    Response
        Response whose content bypasses direct-schema output validation.
    """
    return JSONResponse(_Output(quantity=0))


class _NamedResult(Schema, rename="camel"):
    """Expose fields whose names might conflict with HTTP options."""

    status_code: int
    headers: str


_SHARED = _Output(quantity=5)
_DELIVERIES: list[str] = []


def created() -> _Output:
    """
    Configure a shared result and mutate the source headers before returning.

    Returns
    -------
    _Output
        Instance shared with other controllers to test request isolation.
    """
    headers = {"Location": "/output/5"}
    result = factory.schema(
        _SHARED,
        status_code=HTTPStatus.CREATED,
        headers=headers,
        background=BackgroundTask(_DELIVERIES.append, "created"),
    )
    headers.clear()
    return result


def accepted() -> _Output:
    """
    Return the shared result with different response options.

    Returns
    -------
    _Output
        Result of an accepted operation.
    """
    return factory.schema(_SHARED, status_code=202, headers={"Retry-After": "1"})


def unconfigured() -> _Output:
    """
    Return the shared result without setting response options.

    Returns
    -------
    _Output
        Result that must receive the default JSON response.
    """
    return _SHARED


def equal_result() -> _Output:
    """
    Return a different schema with the same field values.

    Returns
    -------
    _Output
        Equal instance without the original response metadata.
    """
    created()
    return _Output(quantity=_SHARED.quantity)


def invalid_configured() -> _NestedOutput:
    """
    Attach success options to an invalid nested output.

    Returns
    -------
    _NestedOutput
        Result with a mutated child that must fail validation.
    """
    return factory.schema(
        mutated_nested(),
        status_code=201,
        headers={"X-Success": "yes"},
        background=BackgroundTask(_DELIVERIES.append, "invalid"),
    )


class TestSchemaResponses(TestCase):
    """Exercise schema output validation through HTTP transport entry points."""

    async def testResponseOptionsFollowOnlyTheReturnedInstance(self) -> None:
        """
        Dispatch concurrent requests that return the same object.

        Returns
        -------
        None
            Check isolation, header snapshots, background work and output rules.
        """
        _Ready.calls.clear()
        _DELIVERIES.clear()
        routes = {
            f"/{name}": replace(
                make_route(f"/{name}", function=name),
                action={"module": __name__, "function": name},
            )
            for name in ("created", "accepted", "equal_result", "unconfigured")
        }
        kernel, app, _, catch = await boot_kernel(
            routes={"GET": {"static": routes, "dynamic": []}},
        )
        with replace_attribute(type(app), "beginScope", ScopeManager):
            first, second, other = await asyncio.gather(
                dispatch(kernel, "/created"),
                dispatch(kernel, "/accepted"),
                dispatch(kernel, "/equal_result"),
            )
            later = await dispatch(kernel, "/unconfigured")
        self.assertEqual(catch.handled, [])
        self.assertEqual(_Ready.calls, ["ready"] * 4)
        self.assertEqual(first.getStatusCode(), 201)
        self.assertEqual(first.getHeader("Location"), ["/output/5"])
        self.assertFalse(first.hasHeader("Retry-After"))
        self.assertEqual(second.getStatusCode(), 202)
        self.assertEqual(second.getHeader("Retry-After"), ["1"])
        self.assertFalse(second.hasHeader("Location"))
        self.assertIsNone(second.background)
        for result in (other, later):
            self.assertEqual(result.getStatusCode(), 200)
            self.assertFalse(result.hasHeader("Location"))
            self.assertFalse(result.hasHeader("Retry-After"))
            self.assertIsNone(result.background)
        self.assertEqual(_DELIVERIES, [])
        await first.runBackground()
        self.assertEqual(_DELIVERIES, ["created"])

    async def testInvalidResultDiscardsSuccessOptions(self) -> None:
        """
        Reject an invalid child before constructing the configured response.

        Returns
        -------
        None
            Check the original failure, clean headers and absent background work.
        """
        _DELIVERIES.clear()
        route = replace(
            make_route("/output", function="invalid_configured"),
            action={"module": __name__, "function": "invalid_configured"},
        )
        kernel, app, _, catch = await boot_kernel(
            routes={"GET": {"static": {"/output": route}, "dynamic": []}},
        )
        with replace_attribute(type(app), "beginScope", ScopeManager):
            result = await dispatch(kernel, "/output")
        self.assertEqual(result.getStatusCode(), 500)
        self.assertFalse(result.hasHeader("X-Success"))
        self.assertIsNone(result.background)
        self.assertEqual(_DELIVERIES, [])
        self.assertIsInstance(catch.handled[0], ResponseValidationException)
        self.assertIsInstance(catch.handled[0].__cause__, ValidationException)

    async def testSchemaFactoryPreservesConcreteTypeAndFields(self) -> None:
        """
        Keep schema fields independent of HTTP options with matching names.

        Returns
        -------
        None
            Verify instance identity, encoded field names and runtime type hints.
        """
        value = _NamedResult(status_code=7, headers="body")
        hints = get_type_hints(factory.schema)
        self.assertIs(hints["content"], hints["return"])
        self.assertIs(hints["return"].__bound__, Schema)
        async with ScopeManager() as scope:
            scope[Request] = make_request_double("/output")
            result = factory.schema(value, status_code=202, headers={"X-Item": "7"})
            self.assertIs(result, value)
            self.assertEqual(
                msgspec.json.decode(msgspec.json.encode(result)),
                {"statusCode": 7, "headers": "body"},
            )

    async def testSchemaFactoryRequiresAnHttpRequest(self) -> None:
        """
        Reject calls without an active HTTP request.

        Returns
        -------
        None
            Verify that a plain container scope cannot receive HTTP options.
        """
        async with ScopeManager():
            with self.assertRaisesRegex(RuntimeError, "active HTTP request"):
                factory.schema(_SHARED)

    async def testSchemaFactoryRejectsInvalidOptions(self) -> None:
        """
        Validate response options before saving them in the request scope.

        Returns
        -------
        None
            Reject invalid content, status, framing, field values and background work.
        """
        async with ScopeManager() as scope:
            scope[Request] = make_request_double("/output")
            for status in (-1, 100, 199, 204, 205, 304, 600):
                with self.subTest(status=status), self.assertRaises(ValueError):
                    factory.schema(_SHARED, status_code=status)
            for headers in (
                {"invalid name": "1"},
                {"X-Test": "ok\r\nX-Extra: 1"},
                {"X-Test": "🚀"},
                {"X-Test": "a", "x-test": "b"},
                {"Content-Length": "0"},
                {"transfer-ENCODING": "chunked"},
                {"Content-Type": "text/html"},
                {"Content-Type": "application/json; charset=ascii"},
            ):
                with self.subTest(headers=headers), self.assertRaises(ValueError):
                    factory.schema(_SHARED, headers=headers)
            invalid_options: tuple[dict, ...] = (
                {"content": {"quantity": 1}},
                {"status_code": True},
                {"status_code": "201"},
                {"headers": []},
                {"headers": {"X-Item": 7}},
                {"background": object()},
            )
            for options in invalid_options:
                with self.subTest(options=options), self.assertRaises(TypeError):
                    factory.schema(**{"content": _SHARED, **options})

    async def testControllerOutputRunsRulesBeforeSerialization(self) -> None:
        """
        Validate controller outputs through both HTTP transports.

        Returns
        -------
        None
            Assert successful responses and awaited output rules.
        """
        _Ready.calls.clear()
        route = replace(
            make_route("/output", controller="_OutputController"),
            action={
                "module": __name__,
                "class": "_OutputController",
                "method": "show",
            },
        )
        kernel, _app, _responses, catch = await boot_kernel(
            routes={"GET": {"static": {"/output": route}, "dynamic": []}},
        )
        for interface in ("asgi", "rsgi"):
            response = (
                await dispatch(kernel, "/output")
                if interface == "asgi"
                else await kernel.handleRSGI(
                    _StubRsgiScope("/output"),
                    _StubRsgiProtocol(),
                )
            )
            self.assertEqual(response.getStatusCode(), 200)
            self.assertEqual(
                msgspec.json.decode(response.getBody()),
                {"quantity": 2, "state": "ready"},
            )
        self.assertEqual(_Ready.calls, ["ready", "ready"])
        self.assertEqual(catch.handled, [])

    async def testInvalidOutputsAreServerErrorsForApiAndWeb(self) -> None:
        """
        Treat invalid output schemas as server errors for API and web routes.

        Returns
        -------
        None
            Assert HTTP 500 responses and preserved validation causes.
        """
        for kind in ("api", "web"):
            for handler, field, rule in (
                ("invalid_constraint", "quantity", "ge"),
                ("invalid_type", "quantity", "type"),
                ("invalid_rule", "state", "ready"),
                ("mutated_nested", "items[0].quantity", "ge"),
            ):
                with self.subTest(kind=kind, handler=handler):
                    route = replace(
                        make_route("/output", kind=kind, function=handler),
                        action={"module": __name__, "function": handler},
                    )
                    kernel, _app, _responses, catch = await boot_kernel(
                        routes={"GET": {"static": {"/output": route}, "dynamic": []}},
                    )
                    response = await dispatch(kernel, "/output")
                    self.assertEqual(response.getStatusCode(), 500)
                    self.assertEqual(
                        response.getBody(),
                        b"The response schema is invalid.",
                    )
                    self.assertEqual(len(catch.handled), 1)
                    failure = catch.handled[0]
                    self.assertIsInstance(failure, ResponseValidationException)
                    cause = failure.__cause__
                    self.assertIsInstance(cause, ValidationException)
                    self.assertIn(
                        (field, rule),
                        [(item.field, item.rule) for item in cause.failures],
                    )

    async def testOtherResponsesNeverInvokeSchemaValidation(self) -> None:
        """
        Skip schema validation for ordinary response values.

        Returns
        -------
        None
            Assert mappings, plain structs and explicit responses bypass validation.
        """
        kernel, _app, _responses, _catch = await boot_kernel()
        calls: list[object] = []

        async def validate(payload: object, _schema: type) -> object:
            """
            Record and reject an unexpected output validation call.

            Parameters
            ----------
            payload : object
                Unexpected output value to record.
            _schema : type
                Unused validation target.

            Returns
            -------
            NoReturn
                Never return normally.

            Raises
            ------
            AssertionError
                Always, after recording the unexpected payload.
            """
            calls.append(payload)
            error_msg = "Unexpected validation"
            raise AssertionError(error_msg)

        with replace_attribute(Validator, "validate", staticmethod(validate)):
            for path in ("/api", "/dict", "/struct"):
                response = await dispatch(kernel, path)
                self.assertEqual(response.getStatusCode(), 200)
            for handler in ("annotated_mapping", "explicit_response"):
                route = replace(
                    make_route("/output", function=handler),
                    action={"module": __name__, "function": handler},
                )
                selected, _app, _responses, catch = await boot_kernel(
                    routes={"GET": {"static": {"/output": route}, "dynamic": []}},
                )
                response = await dispatch(selected, "/output")
                self.assertEqual(response.getStatusCode(), 200)
                self.assertEqual(catch.handled, [])
        self.assertEqual(calls, [])
