# ruff: noqa: PLC0415, PT009, PT027
# Preserve native unittest assertions and exception checks.
# Import optional benchmark dependencies only after the availability check.
"""
Check native Uvicorn launch and socket configuration.

Run these checks only when the optional Uvicorn dependency is installed.
"""

import socket
import unittest
from contextlib import closing
from importlib import import_module
from importlib.util import find_spec
from typing import Self
from unittest.mock import Mock, patch


@unittest.skipUnless(find_spec("uvicorn") is not None, "Install benchmark dependencies")
class TestUvicornTransport(unittest.TestCase):
    """
    Verify native Uvicorn launching with the multi-worker TCP correction.

    Inspect the listener before workers inherit the socket.
    """

    def testRealListenerDisablesNagleBeforeWorkerSharing(self: Self) -> None:
        """
        Verify TCP_NODELAY propagates from the listener to accepted sockets.

        Returns
        -------
        None
            Check Uvicorn's TCP protocol, inheritable handles, and accepted options.
        """
        from benchmarks.http_compare.uvicorn_server import TcpNoDelayConfig

        config = TcpNoDelayConfig(
            "unused",
            host="127.0.0.1",
            port=0,
            workers=2,
            log_config=None,
        )
        with closing(config.bind_socket()) as listener:
            self.assertEqual(listener.proto, socket.IPPROTO_TCP)
            # Darwin returns the TCP flag bit (4) when enabled.
            self.assertNotEqual(
                listener.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY),
                0,
            )
            self.assertEqual(listener.getsockname()[0], "127.0.0.1")
            self.assertTrue(listener.get_inheritable())
            listener.listen(1)
            with (
                closing(socket.create_connection(listener.getsockname(), timeout=5)),
                closing(listener.accept()[0]) as accepted,
            ):
                self.assertNotEqual(
                    accepted.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY),
                    0,
                )

    def testProtocolZeroListenerStillDisablesNagle(self: Self) -> None:
        """
        Preserve support for native listeners without an explicit protocol.

        Returns
        -------
        None
            Verify that the benchmark configures the original socket in place.
        """
        from benchmarks.http_compare.uvicorn_server import Config, TcpNoDelayConfig

        config = TcpNoDelayConfig("unused", log_config=None)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            self.assertEqual(listener.proto, 0)
            listener.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 0)
            self.assertEqual(
                listener.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY),
                0,
            )
            with patch.object(Config, "bind_socket", return_value=listener):
                self.assertIs(config.bind_socket(), listener)
            self.assertNotEqual(
                listener.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY),
                0,
            )

    def testTcpOptionFailureClosesTheBoundListener(self: Self) -> None:
        """
        Verify TCP configuration failures close the bound listener.

        Returns
        -------
        None
            Check option arguments, error propagation, and socket cleanup.
        """
        from benchmarks.http_compare.uvicorn_server import Config, TcpNoDelayConfig

        error_msg = "TCP_NODELAY unavailable"
        listener = Mock(family=socket.AF_INET)
        listener.setsockopt.side_effect = OSError(error_msg)
        config = TcpNoDelayConfig("unused", log_config=None)
        with (
            patch.object(Config, "bind_socket", return_value=listener),
            self.assertRaisesRegex(OSError, "TCP_NODELAY unavailable"),
        ):
            config.bind_socket()
        listener.setsockopt.assert_called_once_with(
            socket.IPPROTO_TCP,
            socket.TCP_NODELAY,
            1,
        )
        listener.close.assert_called_once_with()

    def testNonTcpListenerIsLeftUnchanged(self: Self) -> None:
        """
        Verify non-TCP listeners remain unchanged.

        Returns
        -------
        None
            Check that no TCP options or premature closure affect the listener.
        """
        from benchmarks.http_compare.uvicorn_server import Config, TcpNoDelayConfig

        listener = Mock(family=socket.AF_UNSPEC)
        config = TcpNoDelayConfig("unused", log_config=None)
        with patch.object(Config, "bind_socket", return_value=listener):
            self.assertIs(config.bind_socket(), listener)
        listener.setsockopt.assert_not_called()
        listener.close.assert_not_called()

    def testLauncherDelegatesToNativeCliAndRestoresConfig(self: Self) -> None:
        """
        Verify native CLI delegation uses a scoped configuration replacement.

        Returns
        -------
        None
            Check CLI invocation and restoration of the native configuration.
        """
        from benchmarks.http_compare import uvicorn_server

        entrypoint = import_module("uvicorn.main")
        native_config = entrypoint.Config

        def native_main() -> None:
            """
            Check the active Uvicorn configuration.

            Returns
            -------
            None
                Confirm the CLI receives the TCP_NODELAY configuration.
            """
            self.assertIs(entrypoint.Config, uvicorn_server.TcpNoDelayConfig)

        with patch.object(entrypoint, "main", side_effect=native_main) as main:
            uvicorn_server.main()
        main.assert_called_once_with()
        self.assertIs(entrypoint.Config, native_config)

    def testLauncherPreservesCliFailuresAndExitCodes(self: Self) -> None:
        """
        Verify native CLI failures and exit codes remain unchanged.

        Returns
        -------
        None
            Check exception identity and configuration restoration after failures.
        """
        from benchmarks.http_compare import uvicorn_server

        entrypoint = import_module("uvicorn.main")
        native_config = entrypoint.Config
        error_msg = "native CLI failed"
        for error in (SystemExit(7), RuntimeError(error_msg)):
            with self.subTest(error=type(error).__name__):
                with (
                    patch.object(entrypoint, "main", side_effect=error),
                    self.assertRaises(type(error)) as caught,
                ):
                    uvicorn_server.main()
                self.assertIs(caught.exception, error)
                self.assertIs(entrypoint.Config, native_config)
