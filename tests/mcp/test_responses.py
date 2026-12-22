# ruff: noqa: ANN201, DTZ001, PT009, PT027, TC001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Native schema compilation resolves Field and Coerce from runtime annotations.
"""Verify MCP response encoding across content types."""

import base64
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID
from unittest.mock import patch
import msgspec
from orionis.container.container import Container
from orionis.mcp.protocol.metadata import ContentAnnotations
from orionis.mcp.protocol.metadata import PromptArgument
from orionis.mcp.protocol.results import CallToolResult
from orionis.mcp.protocol.content import TextContent
from orionis.mcp.responses import McpResponse
from orionis.mcp.server.primitives import Prompt, Resource, Server, Tool
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.metadata import Coerce
from orionis.schemas.validator import Schema as Validator
from orionis.test import TestCase

_SERIALIZED_DATA = {"name": "Caf\u00e9", "values": [1, None, False]}


class _Status(Enum):
    """Represent the enumeration embedded in a native payload."""

    READY = "ready"


class _NativePayload(Schema, omit_defaults=True):
    """Combine aliases and typed values for wire serialization."""

    display_name: str = msgspec.field(name="name")
    created_at: datetime
    amount: Decimal
    identifier: UUID
    status: _Status = _Status.READY


@dataclass
class _NativeEnvelope:
    """Wrap the native payload in a dataclass."""

    payload: _NativePayload


_NATIVE_DATA = _NativePayload(
    display_name="demo",
    created_at=datetime(2026, 10, 13, 16, 21),
    amount=Decimal("12.50"),
    identifier=UUID("12345678-1234-5678-1234-567812345678"),
)
_NATIVE_JSON = {
    "name": "demo",
    "created_at": "2026-10-13T16:21:00",
    "amount": "12.50",
    "identifier": "12345678-1234-5678-1234-567812345678",
}


class _SerializationInput(Schema):
    """Select the MIME type for the response."""

    mime_type: str


class _SerializationTool(Tool[_SerializationInput]):
    """Expose serialized data through a tool."""

    name = "serialized-data"

    def handle(self, payload: _SerializationInput) -> McpResponse:
        """Return application data without serializing it in the handler.

        Parameters
        ----------
        payload : _SerializationInput
            MIME type selected by the test client.

        Returns
        -------
        McpResponse
            Resource content encoded by the shared response builder.
        """
        return McpResponse.resource(
            "demo://serialized",
            _SERIALIZED_DATA,
            payload.mime_type,
        )


class _SerializationPrompt(Prompt):
    """Expose serialized data through a prompt."""

    name = "serialized-data"
    arguments = (PromptArgument(name="mime_type", required=True),)

    def handle(self, mime_type: str) -> McpResponse:
        """Return application data in an assistant prompt message.

        Parameters
        ----------
        mime_type : str
            MIME type selected by the test client.

        Returns
        -------
        McpResponse
            Resource content encoded by the shared response builder.
        """
        return McpResponse.resource(
            "demo://serialized",
            _SERIALIZED_DATA,
            mime_type,
        ).asAssistant()


class _SerializationResource(Resource):
    """Expose serialized data through a resource."""

    uri = "demo://serialized/json"
    mime_type = "application/json"

    def handle(self) -> McpResponse:
        """Return application data using the resource's declared MIME type.

        Returns
        -------
        McpResponse
            Resource content encoded by the shared response builder.
        """
        return McpResponse.structured(_SERIALIZED_DATA)


class _MessagePackResource(_SerializationResource):
    """Serve the serialized resource as MessagePack."""

    uri = "demo://serialized/msgpack"
    mime_type = "application/msgpack"


class _ScalarSerializationResource(_SerializationResource):
    """Serve a scalar resource value."""

    uri = "demo://scalar/json"

    def handle(self) -> McpResponse:
        """Return a JSON scalar for serialization under the declared MIME type.

        Returns
        -------
        McpResponse
            A string value, not a pre-encoded JSON or MessagePack payload.
        """
        return McpResponse.structured("Caf\u00e9")


class _ScalarMessagePackResource(_ScalarSerializationResource):
    """Serve a scalar resource as MessagePack."""

    uri = "demo://scalar/msgpack"
    mime_type = "application/msgpack"


class _TextMessagePackResource(_MessagePackResource):
    """Encode text as a MessagePack resource."""

    uri = "demo://text/msgpack"

    def handle(self) -> McpResponse:
        """Return text using binary framing selected by the resource MIME type.

        Returns
        -------
        McpResponse
            Text which the normalizer serializes as a MessagePack string.
        """
        return McpResponse.text("Caf\u00e9")


class _SerializationServer(Server):
    """Register the serialization tool, resource and prompt."""

    name = "MIME serialization"
    tools = (_SerializationTool,)
    resources = (
        _SerializationResource,
        _MessagePackResource,
        _ScalarSerializationResource,
        _ScalarMessagePackResource,
        _TextMessagePackResource,
    )
    prompts = (_SerializationPrompt,)


class _NativeTool(Tool[_SerializationInput, _NativePayload]):
    """Return native schema values from a tool."""

    name = "native-data"

    def handle(self) -> McpResponse:
        """
        Return a native Schema without application-side conversion.

        Returns
        -------
        McpResponse
            Structured response containing the native schema data.
        """
        return McpResponse.structured(_NATIVE_DATA)


class _NativeResource(Resource):
    """Expose native schema values through a resource."""

    uri = "demo://native"
    mime_type = "application/json"

    def handle(self) -> McpResponse:
        """
        Return a native Schema using the resource MIME type.

        Returns
        -------
        McpResponse
            Structured resource response containing native schema data.
        """
        return McpResponse.structured(_NATIVE_DATA)


class _NativePrompt(Prompt):
    """Expose native schema values through a prompt."""

    name = "native-data"

    def handle(self) -> McpResponse:
        """
        Embed native Schema data in a prompt.

        Returns
        -------
        McpResponse
            Assistant prompt containing an embedded native-data resource.
        """
        return McpResponse.resource("demo://native", _NATIVE_DATA).asAssistant()


class _NativeServer(Server):
    """Register primitives that return native values."""

    name = "Native serialization"
    tools = (_NativeTool,)
    resources = (_NativeResource,)
    prompts = (_NativePrompt,)


class _CoercedOutput(Schema):
    """Declare a structured result whose number explicitly accepts coercion."""

    count: Field[int, Coerce()]


class _CoercedOutputTool(Tool[object, _CoercedOutput]):
    """Return generated JSON alongside independently authored text."""

    name = "coerced-output"
    response = (
        McpResponse.structured({"count": "7"})
        .withContentMeta({"example.org/source": "generated"})
        .withAnnotations(ContentAnnotations(priority=0.5))
        .withMeta({"example.org/result": "retained"})
    )

    def handle(self) -> tuple[McpResponse, ...]:
        """Return the shared response without allowing normalization to mutate it.

        Returns
        -------
        tuple[McpResponse, ...]
            Manual content and the generated structured response.
        """
        return McpResponse.text('{"count":"7"}'), self.response


class _RawCoercedOutputTool(Tool[object, _CoercedOutput]):
    """Return a low-level result whose content is entirely application-owned."""

    name = "raw-coerced-output"

    def handle(self) -> CallToolResult:
        """Return a structured value and manual text through the native result API.

        Returns
        -------
        CallToolResult
            Unnormalized output with explicitly authored content.
        """
        return CallToolResult(
            content=(TextContent(text="manual result"),),
            structuredContent={"count": "7"},
        )


class _CoercedOutputServer(Server):
    """Expose both public response paths to the actual dispatcher."""

    name = "Output coercion"
    tools = (_CoercedOutputTool, _RawCoercedOutputTool)


class TestResponses(TestCase):
    """Preserve JSON scalar/null values and base64 binary contents."""

    def testStructuredJsonValues(self):
        """Verify that arrays, scalars and null are valid modern structured content.

        Returns
        -------
        None
            No return value.
        """
        for value in (None, False, 0, [], {}, "ok", [1, 2]):
            response = McpResponse.structured(value)
            wire = msgspec.json.decode(
                msgspec.json.encode(
                    CallToolResult(
                        content=response.content,
                        structuredContent=response.structured_content,
                    ),
                ),
            )
            self.assertEqual(wire["structuredContent"], value)
            self.assertEqual(msgspec.json.decode(wire["content"][0]["text"]), value)
            self.assertEqual(wire["resultType"], "complete")

    async def testOutputConversionReachesWireAndOnlyUpdatesGeneratedText(self) -> None:
        """Publish the converted output while preserving manual text and metadata.

        Returns
        -------
        None
            No return value.
        """
        app = object.__new__(Container)
        Container.__init__(app)
        client = await self.mcp(_CoercedOutputServer, app=app)
        with patch.object(Validator, "validate", wraps=Validator.validate) as validate:
            wrapped = await client.tool("coerced-output")
            raw = await client.tool("raw-coerced-output")
        self.assertEqual(validate.await_count, 2)
        for response in (wrapped, raw):
            with self.subTest(response=response.message):
                response.assertOk()
                self.assertEqual(
                    response.message["result"]["structuredContent"],
                    {"count": 7},
                )
        content = wrapped.message["result"]["content"]
        self.assertEqual(content[0]["text"], '{"count":"7"}')
        self.assertEqual(msgspec.json.decode(content[1]["text"]), {"count": 7})
        self.assertEqual(content[1]["_meta"]["example.org/source"], "generated")
        self.assertEqual(content[1]["annotations"]["priority"], 0.5)
        self.assertEqual(
            wrapped.message["result"]["_meta"]["example.org/result"],
            "retained",
        )
        self.assertEqual(raw.message["result"]["content"][0]["text"], "manual result")
        original = _CoercedOutputTool.response
        self.assertEqual(original.structured_content, {"count": "7"})
        self.assertEqual(
            msgspec.json.decode(original.content[0].text),
            {"count": "7"},
        )

    async def testResponseCopiesRetainGeneratedAndManualTextOwnership(
        self,
    ) -> None:
        """Track generated content across copies without rewriting substituted text.

        Returns
        -------
        None
            No return value.
        """
        app = object.__new__(Container)
        Container.__init__(app)
        client = await self.mcp(_CoercedOutputServer, app=app)
        for response, text in (
            (
                replace(
                    _CoercedOutputTool.response,
                    meta={"example.org/copied": True},
                ),
                '{"count":7}',
            ),
            (
                replace(
                    _CoercedOutputTool.response,
                    content=(TextContent(text="application-authored replacement"),),
                ),
                "application-authored replacement",
            ),
        ):
            with self.subTest(text=text):
                with patch.object(_CoercedOutputTool, "response", response):
                    result = await client.tool("coerced-output")
                result.assertOk()
                self.assertEqual(
                    result.message["result"]["structuredContent"],
                    {"count": 7},
                )
                self.assertEqual(result.message["result"]["content"][1]["text"], text)

    def testNativeJsonValuesAreNormalized(self) -> None:
        """
        Normalize native types recursively while honoring Struct settings.

        Returns
        -------
        None
            Assert recursive normalization with the declared Struct settings.
        """

        class _TaggedPayload(msgspec.Struct, tag=True):
            """Declare a tagged structure for schema encoding."""

            payload: _NativePayload
            optional: str | msgspec.UnsetType = msgspec.UNSET

        for payload, expected in (
            (_NATIVE_DATA, _NATIVE_JSON),
            (
                {"items": [_NativeEnvelope(_NATIVE_DATA)]},
                {"items": [{"payload": _NATIVE_JSON}]},
            ),
            (
                _TaggedPayload(_NATIVE_DATA),
                {"type": "_TaggedPayload", "payload": _NATIVE_JSON},
            ),
            (_Status.READY, "ready"),
        ):
            with self.subTest(payload=payload):
                response = McpResponse.structured(payload)
                self.assertEqual(response.structured_content, expected)
                self.assertEqual(
                    msgspec.json.decode(response.content[0].text),
                    expected,
                )
                for mime_type in (None, "application/json", "application/example+json"):
                    resource = (
                        McpResponse.resource(
                            "docs://native",
                            payload,
                            mime_type,
                        )
                        .content[0]
                        .resource
                    )
                    self.assertEqual(msgspec.json.decode(resource.text), expected)
        self.assertEqual(_NATIVE_DATA.display_name, "demo")
        self.assertIsInstance(_NATIVE_DATA.created_at, datetime)
        self.assertIsInstance(_NATIVE_DATA.amount, Decimal)

    def testNativeJsonResponsesCaptureIndependentSnapshots(self) -> None:
        """
        Keep normalized response content independent of native mutations.

        Returns
        -------
        None
            Assert that responses retain independent normalized snapshots.
        """
        payload = msgspec.structs.replace(_NATIVE_DATA)
        response = McpResponse.structured(payload)
        resource = McpResponse.resource("docs://native", payload)
        payload.display_name = "changed"
        self.assertEqual(response.structured_content, _NATIVE_JSON)
        self.assertEqual(
            msgspec.json.decode(response.content[0].text),
            _NATIVE_JSON,
        )
        self.assertEqual(
            msgspec.json.decode(resource.content[0].resource.text),
            _NATIVE_JSON,
        )

    def testNativeJsonValuesStillRejectInvalidData(self) -> None:
        """
        Reject invalid nested JSON values after normalization.

        Returns
        -------
        None
            Assert rejection of invalid nested values after normalization.
        """

        class _InvalidPayload(Schema):
            """Supply a payload that the serializer must reject."""

            value: object

        for value in (
            float("nan"),
            float("inf"),
            float("-inf"),
            {1: "key"},
            b"data",
            bytearray(b"data"),
            memoryview(b"data"),
            object(),
        ):
            payload = {"nested": [_InvalidPayload(value)]}
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    McpResponse.structured(payload)
                with self.assertRaises(ValueError):
                    McpResponse.resource("docs://native", payload)

    async def testNativeSerializationWorksAcrossPrimitives(self) -> None:
        """
        Dispatch normalized Schema output through the real MCP wire path.

        Returns
        -------
        None
            Assert native Schema serialization through the MCP dispatcher.
        """

        class _NativeContainer(Container):
            """Isolate services for native response tests."""


        client = await self.mcp(_NativeServer, app=_NativeContainer())
        tool = await client.tool("native-data", {"mime_type": "application/json"})
        resource = await client.request("resources/read", {"uri": "demo://native"})
        prompt = await client.request("prompts/get", {"name": "native-data"})
        for response in (tool, resource, prompt):
            response.assertOk()
        result = tool.message["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(result["structuredContent"], _NATIVE_JSON)
        self.assertEqual(
            msgspec.json.decode(result["content"][0]["text"]),
            _NATIVE_JSON,
        )
        self.assertEqual(
            msgspec.json.decode(resource.message["result"]["contents"][0]["text"]),
            _NATIVE_JSON,
        )
        content = prompt.message["result"]["messages"][0]["content"]["resource"]
        self.assertEqual(msgspec.json.decode(content["text"]), _NATIVE_JSON)

    def testContentFactories(self):
        """Verify that images, audio and blobs use protocol-defined shapes.

        Returns
        -------
        None
            No return value.
        """
        responses = (
            McpResponse.image(b"abc", "image/png"),
            McpResponse.audio(b"abc", "audio/wav"),
            McpResponse.resource("docs://one", b"abc", "application/octet-stream"),
            McpResponse.resourceLink("docs://one", "one"),
        )
        values = [
            msgspec.json.decode(msgspec.json.encode(item.content[0]))
            for item in responses
        ]
        self.assertEqual(
            [item["type"] for item in values],
            ["image", "audio", "resource", "resource_link"],
        )
        self.assertEqual(values[0]["data"], "YWJj")
        self.assertEqual(values[2]["resource"]["blob"], "YWJj")

    def testProgressRejectsNonfiniteValues(self):
        """Do not emit NaN as an invalid JSON number.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        with self.assertRaises(ValueError):
            McpResponse.progress(float("nan"))

    def testMetadataAndAnnotations(self):
        """Keep result and content metadata separate while preserving hints.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        response = (
            McpResponse.text("example")
            .withMeta({"example.com/result": True})
            .withContentMeta({"example.com/content": "note"})
            .withAnnotations(ContentAnnotations(audience=("assistant",), priority=0.5))
        )
        self.assertEqual(response.meta, {"example.com/result": True})
        value = msgspec.json.decode(msgspec.json.encode(response.content[0]))
        self.assertEqual(value["_meta"], {"example.com/content": "note"})
        self.assertEqual(value["annotations"]["priority"], 0.5)
        for factory in (response.withMeta, response.withContentMeta):
            with self.assertRaises(ValueError):
                factory({"io.modelcontextprotocol/serverInfo": {"name": "forged"}})

    def testStructuredRejectsValuesThatJsonWouldCoerce(self):
        """Never silently turn NaN into null or serialize arbitrary Python objects.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        for value in (float("nan"), float("inf"), {1: "key"}, b"binary"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                McpResponse.structured(value)

    def testJsonResourcesSerializeStructuredData(self) -> None:
        """Encode application mappings using JSON MIME types.

        Validates native encoding, declared MIME preservation and text framing.

        Returns
        -------
        None
            No return value.
        """
        payload = {"name": "Caf\u00e9", "values": [1, None, False]}
        for mime_type in (
            "application/json",
            "application/schema+json",
            "Application/JSON; charset=UTF-8",
        ):
            with self.subTest(mime_type=mime_type):
                response = McpResponse.resource("docs://schema", payload, mime_type)
                contents = msgspec.to_builtins(response.content[0])["resource"]
                self.assertEqual(contents["uri"], "docs://schema")
                self.assertEqual(contents["mimeType"], mime_type)
                self.assertEqual(msgspec.json.decode(contents["text"]), payload)
                self.assertNotIn("blob", contents)

    def testMessagePackResourcesSerializeStructuredData(self) -> None:
        """Encode application mappings using MessagePack MIME types.

        Validates lossless binary data and protocol-defined Base64 framing.

        Returns
        -------
        None
            No return value.
        """
        payload = {"name": "Caf\u00e9", "binary": b"\x00\xff", "values": [None, 1]}
        for mime_type in (
            "application/msgpack",
            "application/x-msgpack",
            "application/vnd.msgpack",
            "application/example+msgpack",
            "Application/X-MsgPack; version=1",
        ):
            with self.subTest(mime_type=mime_type):
                response = McpResponse.resource("docs://schema", payload, mime_type)
                contents = msgspec.to_builtins(response.content[0])["resource"]
                self.assertEqual(contents["uri"], "docs://schema")
                self.assertEqual(contents["mimeType"], mime_type)
                encoded = base64.b64decode(contents["blob"], validate=True)
                self.assertEqual(msgspec.msgpack.decode(encoded), payload)
                self.assertNotIn("text", contents)

    def testResourcesInferJsonForStructuredValues(self) -> None:
        """Infer JSON for application values without an explicit MIME type.

        Validates arrays, null, booleans and finite scalar content.

        Returns
        -------
        None
            No return value.
        """
        for payload in (None, False, 0, 1.5, [], {}, (1, 2)):
            with self.subTest(payload=payload):
                response = McpResponse.resource("docs://value", payload)
                contents = msgspec.to_builtins(response.content[0])["resource"]
                self.assertEqual(contents["mimeType"], "application/json")
                expected = McpResponse.structured(payload).structured_content
                self.assertEqual(msgspec.json.decode(contents["text"]), expected)

    def testResourcesPreserveEncodedContent(self) -> None:
        """Keep text and binary buffers compatible with existing callers.

        Validates that pre-encoded JSON and MessagePack are not encoded twice.

        Returns
        -------
        None
            No return value.
        """
        text = msgspec.json.encode(_SERIALIZED_DATA).decode("utf-8")
        response = McpResponse.resource("docs://value", text, "application/json")
        self.assertEqual(response.content[0].resource.text, text)
        binary = msgspec.msgpack.encode(_SERIALIZED_DATA)
        for payload in (binary, bytearray(binary), memoryview(binary)):
            with self.subTest(payload_type=type(payload).__name__):
                response = McpResponse.resource(
                    "docs://value",
                    payload,
                    "application/msgpack",
                )
                contents = msgspec.to_builtins(response.content[0])["resource"]
                encoded = base64.b64decode(contents["blob"], validate=True)
                self.assertEqual(encoded, binary)
        plain = McpResponse.resource("docs://value", "plain text")
        contents = msgspec.to_builtins(plain.content[0])["resource"]
        self.assertEqual(contents["text"], "plain text")
        self.assertNotIn("mimeType", contents)

    def testMessagePackResourcesSerializeScalarValues(self) -> None:
        """Serialize string and scalar values as binary MessagePack content.

        Validates that a MessagePack MIME type always selects binary framing.

        Returns
        -------
        None
            No return value.
        """
        for payload in (None, False, 0, "Caf\u00e9", [1, None]):
            with self.subTest(payload=payload):
                response = McpResponse.resource(
                    "docs://value",
                    payload,
                    "application/msgpack",
                )
                contents = msgspec.to_builtins(response.content[0])["resource"]
                encoded = base64.b64decode(contents["blob"], validate=True)
                self.assertEqual(msgspec.msgpack.decode(encoded), payload)
                self.assertNotIn("text", contents)

    def testJsonResourceValidationMatchesStructuredResponses(self) -> None:
        """Apply the same strict JSON validation to resources and tool output.

        Validates that nonfinite numbers and non-JSON nested data are rejected.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        for payload in (
            float("nan"),
            float("inf"),
            {1: "key"},
            {"binary": b"data"},
            object(),
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    McpResponse.structured(payload)
                with self.assertRaises(ValueError):
                    McpResponse.resource("docs://value", payload, "application/json")

    def testResourcesRejectUnregisteredStructuredMimeTypes(self) -> None:
        """Do not silently stringify data for formats without a codec.

        Validates eager rejection while preserving already encoded content.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        for mime_type in ("text/plain", "application/xml", "application/octet-stream"):
            with self.subTest(mime_type=mime_type):
                with self.assertRaises(ValueError):
                    McpResponse.resource("docs://value", {"value": 1}, mime_type)
                response = McpResponse.resource("docs://value", "encoded", mime_type)
                self.assertEqual(response.content[0].resource.text, "encoded")

    def testResourceSerializationCapturesIndependentSnapshots(self) -> None:
        """Serialize a stable snapshot without changing application data.

        Validates that later mutations do not alter existing response content.

        Returns
        -------
        None
            No return value.
        """
        payload = {"values": [1, None]}
        json_response = McpResponse.resource(
            "docs://value",
            payload,
            "application/json",
        )
        packed_response = McpResponse.resource(
            "docs://value",
            payload,
            "application/msgpack",
        )
        self.assertEqual(payload, {"values": [1, None]})
        payload["values"].append(2)
        text = msgspec.to_builtins(json_response.content[0])["resource"]["text"]
        blob = msgspec.to_builtins(packed_response.content[0])["resource"]["blob"]
        self.assertEqual(msgspec.json.decode(text), {"values": [1, None]})
        encoded = base64.b64decode(blob, validate=True)
        self.assertEqual(msgspec.msgpack.decode(encoded), {"values": [1, None]})

    async def testMimeSerializationWorksAcrossPrimitives(self) -> None:
        """Dispatch identical encoded data through tools, resources and prompts.

        Validates actual native scopes, result schemas and JSON-RPC framing.

        Returns
        -------
        None
            No return value.
        """

        class _SerializationContainer(Container):
            """Isolate services for response serialization tests."""


        client = await self.mcp(_SerializationServer, app=_SerializationContainer())
        for mime_type, uri in (
            ("application/json", "demo://serialized/json"),
            ("application/msgpack", "demo://serialized/msgpack"),
        ):
            with self.subTest(mime_type=mime_type):
                tool = await client.tool("serialized-data", {"mime_type": mime_type})
                resource = await client.request("resources/read", {"uri": uri})
                prompt = await client.request(
                    "prompts/get",
                    {"name": "serialized-data", "arguments": {"mime_type": mime_type}},
                )
                for response in (tool, resource, prompt):
                    response.assertOk()
                    self.assertEqual(response.message["jsonrpc"], "2.0")
                messages = prompt.message["result"]["messages"]
                self.assertEqual(messages[0]["role"], "assistant")
                contents = (
                    tool.message["result"]["content"][0]["resource"],
                    resource.message["result"]["contents"][0],
                    messages[0]["content"]["resource"],
                )
                for content in contents:
                    self.assertEqual(content["mimeType"], mime_type)
                    if mime_type == "application/json":
                        decoded = msgspec.json.decode(content["text"])
                    else:
                        encoded = base64.b64decode(content["blob"], validate=True)
                        decoded = msgspec.msgpack.decode(encoded)
                    self.assertEqual(decoded, _SERIALIZED_DATA)

    async def testResourcesApplyDeclaredMimeToScalarContent(self) -> None:
        """Apply declared resource MIME types without handler-side encoding.

        Validates scalar JSON, structured MessagePack and plain text conversion.

        Returns
        -------
        None
            No return value.
        """

        class _ScalarContainer(Container):
            """Isolate services for scalar response tests."""


        client = await self.mcp(_SerializationServer, app=_ScalarContainer())
        for mime_type, uri in (
            ("application/json", "demo://scalar/json"),
            ("application/msgpack", "demo://scalar/msgpack"),
            ("application/msgpack", "demo://text/msgpack"),
        ):
            with self.subTest(uri=uri):
                response = await client.request("resources/read", {"uri": uri})
                response.assertOk()
                contents = response.message["result"]["contents"][0]
                self.assertEqual(contents["mimeType"], mime_type)
                if mime_type == "application/json":
                    decoded = msgspec.json.decode(contents["text"])
                else:
                    encoded = base64.b64decode(contents["blob"], validate=True)
                    decoded = msgspec.msgpack.decode(encoded)
                self.assertEqual(decoded, "Caf\u00e9")
