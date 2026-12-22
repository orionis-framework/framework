# ruff: noqa: ANN001, ANN201, PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Verify MCP wire encoding and request decoding."""

import msgspec

from orionis.mcp.exceptions import McpProtocolException
from orionis.mcp.protocol.codecs import decode_envelope, decode_params, encode_error
from orionis.mcp.protocol.constants import CLIENT_CAPABILITIES, PROTOCOL_VERSION
from orionis.test import TestCase


class TestCodecs(TestCase):
    """Reject malformed envelopes and legacy negotiation consistently."""

    def request(self, method="tools/call", **params: object):
        """Build a complete modern request.

        Parameters
        ----------
        method : object
            JSON-RPC method carried by the request.
        **params : object
            Method parameters merged with the required protocol metadata.

        Returns
        -------
        JsonRpcRequest
            Decoded envelope containing the supplied method and raw parameters.
        """
        return decode_envelope(
            msgspec.json.encode(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": method,
                    "params": {
                        "_meta": {
                            PROTOCOL_VERSION: "2026-07-28",
                            CLIENT_CAPABILITIES: {},
                        },
                        **params,
                    },
                },
            ),
        )

    def testTypedPayloadStaysInsideArguments(self):
        """Verify that a dependency-looking argument cannot become an invocation kwarg.

        Returns
        -------
        None
            No return value.
        """
        request = self.request(name="weather", arguments={"repository": "attacker"})
        self.assertIsInstance(request.params, msgspec.Raw)
        params = decode_params(request)
        self.assertEqual(params.arguments, {"repository": "attacker"})

    def testInvalidEnvelopes(self):
        """Reject batches, null/bool/fractional IDs and response messages.

        Returns
        -------
        None
            Fail unless the operation raises ``McpProtocolException``.
        """
        for data in (
            b"[]",
            b"null",
            b'{"jsonrpc":"2.0","id":null,"method":"x"}',
            b'{"jsonrpc":"2.0","id":true,"method":"x"}',
            b'{"jsonrpc":"2.0","id":1.5,"method":"x"}',
            b'{"jsonrpc":"2.0","id":1,"result":{}}',
        ):
            with (
                self.subTest(data=data),
                self.assertRaises(McpProtocolException) as caught,
            ):
                decode_envelope(data)
            self.assertEqual(caught.exception.code, -32600)

    def testParseErrorHasNoNullId(self):
        """Omit an unknown request ID from a modern parse error.

        Returns
        -------
        None
            Fail unless the operation raises ``McpProtocolException``.
        """
        with self.assertRaises(McpProtocolException) as caught:
            decode_envelope(b"{")
        result = msgspec.json.decode(encode_error(caught.exception))
        self.assertEqual(result["error"]["code"], -32700)
        self.assertNotIn("id", result)

    def testUnsupportedVersionListsOnlyModern(self):
        """Reject other versions without negotiation or fallback.

        Returns
        -------
        None
            Fail unless the operation raises ``McpProtocolException``.
        """
        request = self.request(
            "server/discover",
            _meta={
                PROTOCOL_VERSION: "1900-01-01",
                CLIENT_CAPABILITIES: {},
            },
        )
        with self.assertRaises(McpProtocolException) as caught:
            decode_params(request)
        result = msgspec.json.decode(encode_error(caught.exception, request.id))
        self.assertEqual(result["error"]["code"], -32022)
        self.assertEqual(result["error"]["data"]["supported"], ["2026-07-28"])

    def testInitializeIsUnknown(self):
        """Keep legacy negotiation outside the dispatcher.

        Returns
        -------
        None
            Fail unless the operation raises ``McpProtocolException``.
        """
        with self.assertRaises(McpProtocolException) as caught:  # NOSONAR
            decode_params(self.request("initialize"))
        self.assertEqual(caught.exception.code, -32601)
        self.assertIn("2026-07-28", caught.exception.message)

    def testMetadataIsMandatory(self):
        """Require protocol metadata on every independent request.

        Returns
        -------
        None
            Fail unless the operation raises ``McpProtocolException``.
        """
        for meta in (
            {},
            {PROTOCOL_VERSION: "2026-07-28"},
            {PROTOCOL_VERSION: "2026-07-28", CLIENT_CAPABILITIES: []},
        ):
            with (  # NOSONAR
                self.subTest(meta=meta),
                self.assertRaises(McpProtocolException) as caught,
            ):
                decode_params(self.request("server/discover", _meta=meta))
            self.assertEqual(caught.exception.code, -32602)

    def testPromptArgumentsAreStrings(self):
        """Reject JSON numbers instead of coercing them into prompt strings.

        Returns
        -------
        None
            Fail unless the operation raises ``McpProtocolException``.
        """
        with self.assertRaises(McpProtocolException):  # NOSONAR
            decode_params(self.request("prompts/get", name="x", arguments={"tone": 1}))

    def testNotificationsHaveNoId(self):
        """Distinguish a notification from a null-ID request.

        Returns
        -------
        None
            Check the identity of ``request.id``.
        """
        request = decode_envelope(
            b'{"jsonrpc":"2.0","method":"notifications/cancelled"}',
        )
        self.assertIs(request.id, msgspec.UNSET)
