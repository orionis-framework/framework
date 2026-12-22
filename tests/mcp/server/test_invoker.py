# ruff: noqa: ANN001, ANN201, ANN202, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Verify signature binding and scoped handler invocation."""

import asyncio
import inspect
from orionis.container.container import Container
from orionis.container.context.scope import ScopedContext
from orionis.mcp.context import McpRequest, mutable_json
from orionis.mcp.invoker import McpInvoker
from orionis.mcp.server.compiler import compile_server, validate_payload
from orionis.mcp.server.primitives import Server, Tool
from orionis.schemas import Schema
from orionis.test import TestCase


class _Repository:
    """Supply a repository through native dependency injection."""

    __slots__ = ()


class _Input(Schema):
    """Accept a payload field named like an injected dependency."""

    repository: str


class _InjectedTool(Tool[_Input]):
    """Keep a trusted service and a similarly named payload field distinct."""

    name = "injected"

    async def handle(
        self,
        payload: _Input,
        repository: _Repository,
        *,
        request: McpRequest,
        mode: str = "native",
    ) -> tuple[object, ...]:
        """Expose resolved arguments for the integration test.

        Parameters
        ----------
        payload : _Input
            Client input containing a field named like the injected service.
        repository : _Repository
            Repository resolved by the container.
        request : McpRequest
            Current MCP request used to identify the invocation.
        mode : str
            Keyword-only mode retained when the caller omits it.

        Returns
        -------
        tuple[object, ...]
            Client field, injected repository, request identifier and invocation mode.
        """
        await asyncio.sleep(0)
        return payload.repository, repository, request.id, mode


class _Server(Server):
    """Provide an immutable registry for invoker tests."""

    name = "Binding"
    tools = (_InjectedTool,)


class TestInvoker(TestCase):
    """Run independent call scopes without bootstrapping an HTTP application."""

    def setUp(self):
        """Isolate the container singleton registry and any reactor ambient scope.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self.instances = dict(Container._instances)
        self.scope_token = ScopedContext.setCurrentScope(None)
        self.app = type("_McpTestContainer", (Container,), {})()

    def tearDown(self):
        """Restore all shared container test state.

        Returns
        -------
        None
            Clean up the test fixture.
        """
        Container._instances.clear()
        Container._instances.update(self.instances)
        ScopedContext.reset(self.scope_token)

    async def testPayloadCannotOverrideDependency(self):
        """Verify that a malicious repository argument remains inside the typed payload.

        Returns
        -------
        None
            Check the value of ``result`` against the expected result.
        """
        repository = _Repository()
        self.app.instance(_Repository, repository)
        primitive = compile_server(_Server).tools["injected"]
        request = McpRequest(
            id=1,
            method="tools/call",
            arguments={"repository": "attacker"},
        )
        payload = await validate_payload(primitive, request.arguments)
        instance = await self.app.build(primitive.definition)
        result = await primitive.handler.invoke(instance, self.app, request, payload)
        self.assertEqual(result, ("attacker", repository, 1, "native"))

    async def testConcurrentScopesDoNotShareRequestOrDependency(self):
        """Isolate scoped dependencies and immutable requests across calls.

        Returns
        -------
        None
            No return value.
        """
        self.app.scoped(_Repository, _Repository)
        primitive = compile_server(_Server).tools["injected"]

        async def invoke(identifier):
            """Invoke the handler with the supplied arguments.

            Parameters
            ----------
            identifier : object
                Identifier shared by the request and its matching payload.

            Returns
            -------
            tuple[object, ...]
                Arguments observed by the handler within this request scope.
            """
            async with self.app.beginScope():
                request = McpRequest(id=identifier, method="tools/call")
                payload = _Input(str(identifier))
                instance = await self.app.build(primitive.definition)
                return await primitive.handler.invoke(
                    instance,
                    self.app,
                    request,
                    payload,
                )

        first, second = await asyncio.gather(invoke(1), invoke(2))
        self.assertIsNot(first[1], second[1])
        self.assertEqual((first[2], second[2]), (1, 2))

    async def testGeneratorsAreNotConsumedOrAwaited(self):
        """Verify that the dispatcher owns generator iteration and lifecycle cleanup.

        Returns
        -------
        None
            No return value.
        """

        class Streaming:
            """Produce output through an asynchronous generator."""

            async def handle(self):
                """Produce an async iterator, not an awaitable result.

                Yields
                ------
                object
                    Values produced by the asynchronous or synchronous fixture.
                """
                yield "part"

        result = await McpInvoker.compile(Streaming, "handle").invoke(
            Streaming(),
            self.app,
            McpRequest(id=1, method="tools/call"),
        )
        self.assertTrue(inspect.isasyncgen(result))
        self.assertEqual(await anext(result), "part")
        await result.aclose()

    def testVariadicHandlerIsRejected(self):
        """Verify that broad kwargs cannot create an alternate payload-to-DI channel.

        Returns
        -------
        None
            Fail unless the operation raises ``TypeError``.
        """

        class Unsafe:
            """Declare a variadic handler for signature rejection."""

            def handle(self, **arguments: object):
                """Declare the unsupported signature.

                Parameters
                ----------
                **arguments : object
                    Variadic keyword arguments rejected by the handler compiler.

                Returns
                -------
                dict[str, object]
                    The keyword arguments accepted by the unsupported handler signature.
                """
                return arguments

        with self.assertRaisesRegex(TypeError, "variadic"):
            McpInvoker.compile(Unsafe, "handle")

    def testRequestDetachesNestedMutableInput(self):
        """Detach nested request data from later caller mutations.

        Returns
        -------
        None
            Fail unless the operation raises ``TypeError``.
        """
        original = {"nested": {"items": [1]}}
        request = McpRequest(id=1, method="tools/call", arguments=original)
        original["nested"]["items"].append(2)
        self.assertEqual(mutable_json(request.arguments), {"nested": {"items": [1]}})
        with self.assertRaises(TypeError):
            request.arguments["nested"]["new"] = True
