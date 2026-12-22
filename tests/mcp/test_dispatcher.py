# ruff: noqa: ANN201, ANN202, PT009, TC001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Native handler injection and schema compilation evaluate these annotations.
"""Exercise tool, prompt and resource dispatch on a native container."""

import asyncio
from orionis.container.container import Container
from orionis.mcp.config import McpConfig
from orionis.mcp.context import McpRequest
from orionis.mcp.protocol.constants import (
    CLIENT_CAPABILITIES,
    SERVER_INFO,
    SUBSCRIPTION_ID,
)
from orionis.mcp.protocol.metadata import PromptArgument
from orionis.mcp.protocol.results import CallToolResult, Completion, InputRequiredResult
from orionis.mcp.responses import McpResponse
from orionis.mcp.server.catalog import ToolCatalog
from orionis.mcp.server.primitives import Prompt, Resource, Server, Tool
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.rule import Rule
from orionis.test import TestCase


class _NonNegativeAsync(Rule):
    """Reject invalid values only through native asynchronous enforcement."""

    async def enforce(
        self,
        _field: str,
        value: object,
        _instance: object,
    ) -> bool:
        """
        Suspend before checking the value on the current event loop.

        Parameters
        ----------
        _field : str
            Unused name of the field under validation.
        value : object
            Candidate value checked after suspension.
        _instance : object
            Unused schema instance containing the field.

        Returns
        -------
        bool
            Whether the value is a non-negative integer.
        """
        await asyncio.sleep(0)
        return isinstance(value, int) and value >= 0


class _ValidatedValue(Schema):
    """Require a value that passes asynchronous validation."""

    value: Field[int, _NonNegativeAsync()]


class _ValidatedInput(_ValidatedValue):
    """Apply the value rule to incoming tool arguments."""

    invalid_output: bool = False


class _AsyncOutputTool(Tool[_ValidatedInput, _ValidatedValue]):
    """Return a value subject to asynchronous output validation."""

    name = "async-output"

    async def handle(self, payload: _ValidatedInput):
        """
        Return structured content requiring asynchronous output validation.

        Parameters
        ----------
        payload : _ValidatedInput
            Validated input controlling the output value.

        Returns
        -------
        McpResponse
            Structured response subject to asynchronous schema validation.
        """
        return McpResponse.structured(
            {
                "value": -1 if payload.invalid_output else payload.value,
            },
        )


class _AsyncProtocolOutputTool(Tool[_ValidatedInput, _ValidatedValue]):
    """Wrap the output value in a protocol result."""

    name = "async-protocol-output"

    async def handle(self, payload: _ValidatedInput):
        """
        Return a protocol result requiring the same output validation.

        Parameters
        ----------
        payload : _ValidatedInput
            Validated input controlling the output value.

        Returns
        -------
        CallToolResult
            Protocol result subject to asynchronous schema validation.
        """
        return CallToolResult(
            content=(),
            structuredContent={
                "value": -1 if payload.invalid_output else payload.value,
            },
        )


class _AsyncStreamingOutputTool(Tool[_ValidatedInput, _ValidatedValue]):
    """Stream typed output subject to asynchronous validation."""

    name = "async-streaming-output"

    async def handle(self, payload: _ValidatedInput):
        """
        Yield structured content validated before the final stream result.

        Parameters
        ----------
        payload : _ValidatedInput
            Validated input controlling the output value.

        Yields
        ------
        McpResponse
            Structured response validated before the stream completes.
        """
        yield McpResponse.structured(
            {
                "value": -1 if payload.invalid_output else payload.value,
            },
        )


class _AsyncValidationServer(Server):
    """Register tools that exercise asynchronous validation."""

    name = "Async Validation"
    tools = (_AsyncOutputTool, _AsyncProtocolOutputTool, _AsyncStreamingOutputTool)


class _Repository:
    """Supply a repository through native dependency injection."""

    __slots__ = ()

    def location(self) -> str:
        """Return server-owned data.

        Returns
        -------
        str
            A trusted location marker independent of the client's input.
        """
        return "trusted"


class _Input(Schema):
    """Accept a location as a tool argument."""

    location: str


class _Weather(Tool[_Input]):
    """Resolve the weather response using an injected repository."""

    name = "weather"

    async def handle(self, payload: _Input, repository: _Repository):
        """Use DI regardless of similarly named client keys.

        Parameters
        ----------
        payload : _Input
            Validated client input carrying the requested location.
        repository : _Repository
            Service providing the independently resolved location.

        Returns
        -------
        McpResponse
            Text combining the submitted location with the repository's marker.
        """
        return McpResponse.text(f"{payload.location}:{repository.location()}")


class _Hidden(_Weather):
    """Control tool discovery through the registration hook."""

    name = "hidden"

    async def shouldRegister(self, request: McpRequest) -> bool:
        """Hide the tool independently on each request.

        Parameters
        ----------
        request : McpRequest
            Request metadata controlling tool visibility.

        Returns
        -------
        bool
            Whether the request metadata explicitly enables the tool.
        """
        return request.meta.get("visible") is True


class _Denied(_Weather):
    """Reject calls through the tool authorization hook."""

    name = "denied"

    async def authorize(self) -> bool:
        """Deny direct and catalog invocations.

        Returns
        -------
        bool
            False for both direct and catalog calls.
        """
        return False


class _Structured(Tool[_Input, list[int]]):
    """Return a list as structured tool output."""

    name = "structured"

    async def handle(self, payload: _Input):
        """Return scalar-compatible modern structured output.

        Parameters
        ----------
        payload : _Input
            Weather input whose location length is returned as structured content.

        Returns
        -------
        McpResponse
            Structured content containing the length of the supplied location.
        """
        return McpResponse.structured([len(payload.location)])


class _Stream(Tool):
    """Produce a stream of tool responses."""

    name = "stream"

    async def handle(self):
        """Yield progress before final content.

        Yields
        ------
        object
            Values produced by the asynchronous or synchronous fixture.
        """
        yield McpResponse.progress(1, 2)
        yield McpResponse.progress(2, 2)
        yield McpResponse.text("finished")


class _Broken(Tool):
    """Raise an error during tool execution."""

    name = "broken"

    async def handle(self):
        """Throw a secret-bearing internal exception.

        Returns
        -------
        None
            Raise ``RuntimeError`` instead of returning a value.
        """
        message = "postgresql://secret-db/private/path.py"
        raise RuntimeError(message)


class _Document(Resource):
    """Expose a document at a fixed resource URI."""

    name = "document"
    uri = "docs://guide"

    async def handle(self):
        """Read text without filesystem interpretation.

        Returns
        -------
        McpResponse
            The guide text served by the in-memory resource.
        """
        return McpResponse.text("guide")


class _Profile(Resource):
    """Read a profile from a templated resource URI."""

    name = "profile"
    uri_template = "users://{user_id}/profile"

    async def handle(self, request: McpRequest):
        """Read URI template variables from immutable request context.

        Parameters
        ----------
        request : McpRequest
            Resource request carrying the matched user identifier.

        Returns
        -------
        McpResponse
            Text containing the user identifier extracted from the URI template.
        """
        return McpResponse.text(request.params["user_id"])


class _Prompt(Prompt):
    """Build a prompt and supply argument completions."""

    name = "describe"
    description = "Describe a place"
    arguments = (PromptArgument(name="tone", required=True),)

    async def handle(self, request: McpRequest):
        """Return protocol roles and validated prompt arguments.

        Parameters
        ----------
        request : McpRequest
            Prompt request carrying the validated tone argument.

        Returns
        -------
        list[McpResponse]
            An assistant instruction followed by the requested tone.
        """
        return [
            McpResponse.text("Explain").asAssistant(),
            McpResponse.text(request.arguments["tone"]),
        ]

    async def complete(self):
        """Offer bounded suggestions after authorization.

        Returns
        -------
        Completion
            The two tone suggestions available to the authorized caller.
        """
        return Completion(values=("formal", "friendly"))


class _Elicit(Tool):
    """Request additional input during a tool call."""

    name = "elicit"

    async def handle(self, request: McpRequest):
        """Return explicit additional-input requests without retaining state.

        Parameters
        ----------
        request : McpRequest
            Request whose input responses distinguish a retry from the initial call.

        Returns
        -------
        InputRequiredResult or McpResponse
            An input request on the first call or an acknowledgement on retry.
        """
        if request.input_responses:
            return McpResponse.text("received")
        return InputRequiredResult(
            inputRequests={
                "choice": {
                    "method": "elicitation/create",
                    "params": {
                        "message": "Choose",
                        "requestedSchema": {
                            "type": "object",
                            "properties": {"answer": {"type": "string"}},
                        },
                    },
                },
            },
        )


class _Server(Server):
    """Register the primitives used by the dispatcher tests."""

    name = "Test Server"
    tools = (_Weather, _Hidden, _Denied, _Structured, _Stream, _Broken, _Elicit)
    resources = (_Document, _Profile)
    prompts = (_Prompt,)
    list_changed = True
    resource_subscriptions = True


class _CatalogServer(Server):
    """Publish weather tools through a tool catalog."""

    name = "Catalog"
    tools = (ToolCatalog(_Weather, _Hidden, _Denied),)


class TestDispatcher(TestCase):
    """Run production protocol dispatch with actual native DI and scopes."""

    async def asyncSetUp(self) -> None:
        """Provide an isolated native container, never a second Application.

        Returns
        -------
        None
            Prepare a native test client on the isolated container.
        """

        class _TestContainer(Container):
            """Isolate dispatcher services in a fresh container."""


        self.app = _TestContainer()
        self.client = await self.mcp(_Server, app=self.app)

    async def testAsyncRulesValidateInputsAndEveryOutputPath(self):
        """
        Await native schema rules for regular, protocol and streaming results.

        Returns
        -------
        None
            Assert awaited input and output rules across all response paths.
        """
        client = await self.mcp(_AsyncValidationServer, app=self.app)
        for tool in _AsyncValidationServer.tools:
            with self.subTest(tool=tool.name):
                valid = await client.tool(tool.name, {"value": 2})
                valid.assertOk()
                self.assertEqual(
                    valid.message["result"]["structuredContent"],
                    {"value": 2},
                )

                invalid_input = await client.tool(tool.name, {"value": -1})
                self.assertTrue(invalid_input.message["result"]["isError"])
                self.assertEqual(
                    invalid_input.message["result"]["content"][0]["text"],
                    "Invalid tool arguments",
                )

                invalid_output = await client.tool(
                    tool.name,
                    {"value": 2, "invalid_output": True},
                )
                self.assertTrue(invalid_output.message["result"]["isError"])
                self.assertEqual(
                    invalid_output.message["result"]["content"][0]["text"],
                    "Tool execution failed",
                )

    async def testDiscoveryAndCacheMetadata(self):
        """Verify that discovery advertises only implemented modern capabilities.

        Returns
        -------
        None
            No return value.
        """
        response = await self.client.request("server/discover")
        result = response.message["result"]
        self.assertEqual(result["supportedVersions"], ["2026-07-28"])
        self.assertEqual(result["_meta"][SERVER_INFO]["name"], "Test Server")
        self.assertEqual((result["ttlMs"], result["cacheScope"]), (0, "private"))
        self.assertIn("completions", result["capabilities"])

    async def testDependencyOverrideCannotEscapePayload(self):
        """Verify that a client argument cannot replace a trusted container service.

        Returns
        -------
        None
            No return value.
        """
        response = await self.client.tool(
            "weather",
            {"location": "Bogota", "repository": "evil"},
        )
        response.assertOk()
        response.assertTextContains("Bogota:trusted")
        invalid = await self.client.tool("weather", {"location": 42})
        self.assertTrue(invalid.message["result"]["isError"])

    async def testAvailabilityAuthorizationAndStatelessness(self):
        """List visibility and direct invocation use the same checks every time.

        Returns
        -------
        None
            No return value.
        """
        listed = await self.client.request("tools/list")
        names = [item["name"] for item in listed.message["result"]["tools"]]
        self.assertNotIn("hidden", names)
        self.assertNotIn("denied", names)
        for name in ("hidden", "denied"):
            denied = await self.client.tool(name, {"location": "x"})
            self.assertIn("error", denied.message)
        visible = await self.client.request(
            "tools/call",
            {"name": "hidden", "arguments": {"location": "x"}},
            meta={"visible": True},
        )
        visible.assertOk()
        hidden_again = await self.client.tool("hidden", {"location": "x"})
        self.assertIn("error", hidden_again.message)

    async def testProgressRequiresToken(self):
        """Verify that progress is request-scoped and emitted only with client opt-in.

        Returns
        -------
        None
            No return value.
        """
        silent = await self.client.tool("stream")
        self.assertEqual(silent.notifications, ())
        response = await self.client.request(
            "tools/call",
            {"name": "stream"},
            meta={"progressToken": "job"},
        )
        self.assertEqual(
            [item["params"]["progress"] for item in response.notifications],
            [1, 2],
        )
        response.assertTextContains("finished")

    async def testResourcesTemplatesAndPromptRoles(self):
        """Distinguish resource, URI template and prompt result schemas.

        Returns
        -------
        None
            No return value.
        """
        resource = await self.client.request(
            "resources/read",
            {"uri": "users://42/profile"},
        )
        self.assertEqual(resource.message["result"]["contents"][0]["text"], "42")
        prompt = await self.client.request(
            "prompts/get",
            {"name": "describe", "arguments": {"tone": "friendly"}},
        )
        self.assertEqual(
            [item["role"] for item in prompt.message["result"]["messages"]],
            ["assistant", "user"],
        )
        missing = await self.client.request("prompts/get", {"name": "describe"})
        self.assertEqual(missing.message["error"]["code"], -32602)

    async def testOutputAndSanitizedErrors(self):
        """Validate declared structured output and hide internal exception detail.

        Returns
        -------
        None
            No return value.
        """
        result = await self.client.tool("structured", {"location": "abc"})
        self.assertEqual(result.message["result"]["structuredContent"], [3])
        error = await self.client.tool("broken")
        self.assertTrue(error.message["result"]["isError"])
        self.assertNotIn("secret-db", str(error.message))

    async def testPaginationIsStateless(self):
        """Resume a cursor on a fresh dispatcher with the same definition.

        Returns
        -------
        None
            No return value.
        """
        first = await self.mcp(_Server, McpConfig(default_page_size=2), app=self.app)
        second = await self.mcp(_Server, McpConfig(default_page_size=2), app=self.app)
        page = await first.request("tools/list")
        cursor = page.message["result"]["nextCursor"]
        following = await second.request("tools/list", {"cursor": cursor})
        self.assertTrue(following.message["result"]["tools"])
        self.assertNotEqual(
            page.message["result"]["tools"],
            following.message["result"]["tools"],
        )

    async def testCompletion(self):
        """Resolve suggestions through the compiled provider.

        Returns
        -------
        None
            No return value.
        """
        result = await self.client.request(
            "completion/complete",
            {
                "ref": {"type": "ref/prompt", "name": "describe"},
                "argument": {"name": "tone", "value": "f"},
            },
        )
        self.assertEqual(
            result.message["result"]["completion"]["values"],
            ["formal", "friendly"],
        )

    async def testMrtrCapabilityAndRetry(self):
        """Request additional input explicitly and retry on a fresh instance.

        Returns
        -------
        None
            No return value.
        """
        denied = await self.client.tool("elicit")
        self.assertEqual(denied.message["error"]["code"], -32021)
        response = await self.client.request(
            "tools/call",
            {"name": "elicit"},
            meta={CLIENT_CAPABILITIES: {"elicitation": {"form": {}}}},
        )
        self.assertEqual(response.message["result"]["resultType"], "input_required")
        other = await self.mcp(_Server, app=self.app)
        retried = await other.request(
            "tools/call",
            {
                "name": "elicit",
                "inputResponses": {
                    "choice": {"action": "accept", "content": {"answer": "yes"}},
                },
            },
            request_id=2,
        )
        retried.assertTextContains("received")

    async def testSubscriptionsAcknowledgeFirstAndCleanup(self):
        """Verify that notification correlation uses the original request ID.

        Returns
        -------
        None
            No return value.
        """
        stream = self.client.stream(
            "subscriptions/listen",
            {"notifications": {"toolsListChanged": True}},
            request_id="sub",
        )
        ack = await anext(stream)
        self.assertEqual(ack["params"]["_meta"][SUBSCRIPTION_ID], "sub")
        await self.client.dispatcher.bus.publish(
            _Server,
            "notifications/tools/list_changed",
        )
        change = await anext(stream)
        self.assertEqual(change["method"], "notifications/tools/list_changed")
        await stream.aclose()
        self.assertEqual(self.client.dispatcher.bus.listenerCount, 0)

    async def testCatalogAccessCannotBypassAuth(self):
        """Verify that synthetic tools hide entries and reuse the ordinary invoker.

        Returns
        -------
        None
            No return value.
        """
        client = await self.mcp(_CatalogServer, app=self.app)
        listed = await client.request("tools/list")
        self.assertEqual(
            [item["name"] for item in listed.message["result"]["tools"]],
            ["execute_tools", "search_tools"],
        )
        found = await client.tool("search_tools", {"query": "weather"})
        self.assertEqual(
            found.message["result"]["structuredContent"]["tools"][0]["name"],
            "weather",
        )
        executed = await client.tool(
            "execute_tools",
            {"calls": [{"name": "weather", "arguments": {"location": "x"}}]},
        )
        executed.assertOk()
        denied = await client.tool(
            "execute_tools",
            {"calls": [{"name": "denied", "arguments": {"location": "x"}}]},
        )
        self.assertIn("error", denied.message)

    async def testConcurrentPayloadsRemainIsolated(self):
        """Verify that concurrent calls have independent contexts and native scopes.

        Returns
        -------
        None
            No return value.
        """
        results = await asyncio.gather(
            *(self.client.tool("weather", {"location": str(i)}) for i in range(12)),
        )
        self.assertEqual(
            [item.message["result"]["content"][0]["text"] for item in results],
            [f"{i}:trusted" for i in range(12)],
        )
