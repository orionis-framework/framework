# ruff: noqa: ANN001, ANN201, ANN202, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Verify authentication and continuity of MCP state across workers."""

import base64
from dataclasses import replace
import msgspec
from orionis.auth.context.context import AuthenticationContext
from orionis.auth.contracts.authenticatable import IAuthenticatable
from orionis.container.container import Container
from orionis.container.context.scope import ScopedContext
from orionis.encrypter.encrypter import Encrypter
from orionis.mcp.context import McpRequest
from orionis.mcp.exceptions import McpInvalidParams
from orionis.mcp.state import McpState
from orionis.test import TestCase


class _App(Container):
    """Provide real container lifetimes and deterministic test encryption config."""

    def config(self, key, default=None):
        """Return isolated configuration without bootstrapping unrelated providers.

        Parameters
        ----------
        key : object
            Application key or cipher setting to read.
        default : object
            Fallback for unrecognized configuration paths.

        Returns
        -------
        object
            The isolated key or cipher setting, or the caller's fallback.
        """
        return {"app.key": b"1" * 32, "app.cipher": "AES-256-GCM"}.get(key, default)


class _Identity(IAuthenticatable):
    """Implement the authentication contract for MCP state tests."""

    def __init__(self, identifier) -> None:
        """Retain the exact identifier type.

        Parameters
        ----------
        identifier : object
            Identity key preserved without string conversion.

        Returns
        -------
        None
            Initialize ``identifier`` on the instance.
        """
        self.identifier = identifier

    def getAuthIdentifierName(self):
        """Return the application identifier attribute.

        Returns
        -------
        str
            The name of the attribute holding the identity key.
        """
        return "identifier"

    def getAuthIdentifier(self):
        """Return the native identifier without string coercion.

        Returns
        -------
        object
            The authentication identifier in its original Python type.
        """
        return self.identifier

    def getAuthPassword(self):
        """Return the password placeholder used by the test identity.

        Returns
        -------
        str
            An empty password placeholder for the test identity.
        """
        return ""


class TestMcpState(TestCase):
    """Verify authentication across workers with stateless MCP requests."""

    def setUp(self):
        """Isolate framework scope and construct two independent native encrypters.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self.instances = dict(Container._instances)
        self.scope = ScopedContext.setCurrentScope(None)
        self.app = _App()
        self.encrypter = Encrypter(self.app)
        self.state = McpState(self.app, self.encrypter)
        self.worker = McpState(self.app, Encrypter(self.app))
        self.request = McpRequest(
            id=1,
            method="tools/call",
            server_id="app.ai.Server",
            arguments={"amount": 10},
            params={"name": "transfer"},
            authentication=AuthenticationContext(
                _Identity(7),
                guard="api",
                credential_id="credential-one",
            ),
        )

    def tearDown(self):
        """Restore the test runner's container and scope state.

        Returns
        -------
        None
            Clean up the test fixture.
        """
        Container._instances.clear()
        Container._instances.update(self.instances)
        ScopedContext.reset(self.scope)

    def testCrossWorkerRetryUsesFreshId(self):
        """Bind retry state only to the stable parts of the request.

        Returns
        -------
        None
            No return value.
        """
        token = self.state.seal(self.request, {"step": 1, "nullable": None})
        retry = replace(
            self.request,
            id="retry",
            request_state=token,
            meta={"traceparent": "new-trace"},
        )
        self.assertEqual(self.worker.open(retry), {"step": 1, "nullable": None})

    def testRequestServerAndPrincipalBinding(self):
        """Prevent other identities, credentials, methods or servers reusing state.

        Returns
        -------
        None
            Fail unless the operation raises ``McpInvalidParams``.
        """
        token = self.state.seal(self.request, {"approved": True})
        retry = replace(self.request, request_state=token)
        variants = (
            {"server_id": "app.ai.OtherServer"},
            {"arguments": {"amount": 20}},
            {"params": {"name": "other"}},
            {"method": "prompts/get"},
            {
                "authentication": AuthenticationContext(
                    _Identity("7"),
                    guard="api",
                    credential_id="credential-one",
                ),
            },
            {
                "authentication": AuthenticationContext(
                    _Identity(7),
                    guard="api",
                    credential_id="credential-two",
                ),
            },
            {
                "authentication": AuthenticationContext(
                    _Identity(7),
                    guard="web",
                    credential_id="credential-one",
                ),
            },
        )
        for changes in variants:
            with (
                self.subTest(changes=changes),
                self.assertRaises(McpInvalidParams),
            ):  # NOSONAR
                self.worker.open(replace(retry, **changes))

    def testExpiryAndWrongPurpose(self):
        """Reject authenticated envelopes that are stale or intended for another API.

        Returns
        -------
        None
            Fail unless the operation raises ``McpInvalidParams``.
        """
        token = self.state.seal(self.request, {"step": 1})
        payload = msgspec.json.decode(self.encrypter.decrypt(token))
        for changes in ({"expires": 1}, {"purpose": "other"}, {"expires": True}):
            altered = self.encrypter.encrypt(
                msgspec.json.encode({**payload, **changes}).decode(),
            )
            with (
                self.subTest(changes=changes),
                self.assertRaises(McpInvalidParams),
            ):  # NOSONAR
                self.worker.open(replace(self.request, request_state=altered))

    def testTamperAndCipherDowngrade(self):
        """Verify native AEAD authentication and configured cipher enforcement.

        Returns
        -------
        None
            Fail unless the operation raises ``McpInvalidParams``.
        """
        token = self.state.seal(self.request, {"step": 1})
        envelope = msgspec.json.decode(base64.b64decode(token))
        ciphertext = bytearray(base64.b64decode(envelope["value"]))
        ciphertext[0] ^= 1
        for changes in (
            {"value": base64.b64encode(ciphertext).decode()},
            {"cipher": "AES-256-CBC", "tag": None},
            {"tag": None},
        ):
            altered = base64.b64encode(
                msgspec.json.encode({**envelope, **changes}),
            ).decode()
            with (
                self.subTest(changes=changes),
                self.assertRaises(McpInvalidParams),
            ):  # NOSONAR
                self.worker.open(replace(self.request, request_state=altered))

    def testInvalidTtlAndMissingServerContext(self):
        """Fail clearly before sealing unbound or unexpectedly long-lived state.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        for ttl in (0, -1, True):
            with self.subTest(ttl=ttl), self.assertRaises(ValueError):
                self.state.seal(self.request, {}, ttl=ttl)
        with self.assertRaises(ValueError):  # NOSONAR
            self.state.seal(replace(self.request, server_id=""), {})

    def testCbcIsNotAcceptedForMrtrState(self):
        """Reject legacy CBC even when a custom configuration bypasses validation.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """

        class _CbcApp(_App):
            """Configure the application to use CBC encryption."""

            def config(self, key, default=None):
                """Select a rejected legacy cipher through a custom configuration.

                Parameters
                ----------
                key : object
                    Configuration path intercepted for the legacy cipher check.
                default : object
                    Fallback passed to the parent settings lookup.

                Returns
                -------
                object
                    The legacy cipher override or the inherited configuration value.
                """
                return (
                    "AES-256-CBC"
                    if key == "app.cipher"
                    else super().config(key, default)
                )

        app = _CbcApp()
        with self.assertRaisesRegex(ValueError, "MCP requestState"):
            McpState(app, self.encrypter)
