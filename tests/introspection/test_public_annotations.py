# ruff: noqa: PT009
# Retain native assertions for runtime type identities.
"""
Exercise exported callables that depend on deferred annotations.

Check concrete types separately from the string representation of a signature.
"""

from collections.abc import AsyncIterator
from inspect import signature
from typing import get_origin, get_type_hints
from unittest import TestCase

from orionis.console.base.listener import BaseTaskListener
from orionis.console.entities.task_event import TaskEvent
from orionis.container.contracts.container import IContainer
from orionis.http import WebSocket, WebSocketMiddleware
from orionis.http.adapters.websocket.contracts.transport import IWebSocketTransport
from orionis.test import McpTestClient


class TestPublicAnnotations(TestCase):
    """
    Resolve runtime hints on public callbacks and test clients.

    Inspect these entry points without an application or transport.
    """

    def testListenerEventsResolveToThePayload(self) -> None:
        """
        Inspect each scheduled task callback without relying on string annotations.

        Returns
        -------
        None
            Require the concrete event entity for every callback.
        """
        for name, method in vars(BaseTaskListener).items():
            if name.startswith("onTask"):
                with self.subTest(name=name):
                    self.assertIs(
                        signature(method).parameters["event"].annotation,
                        TaskEvent,
                    )
                    self.assertIs(get_type_hints(method)["event"], TaskEvent)

    def testWebSocketAndMcpAnnotationsResolve(self) -> None:
        """
        Resolve transport, middleware and streaming signatures on Python 3.14.

        Returns
        -------
        None
            Require real classes and an asynchronous iterator for streaming.
        """
        for target in (
            WebSocket,
            WebSocket.accept,
            WebSocketMiddleware.handle,
            McpTestClient,
            McpTestClient.stream,
        ):
            with self.subTest(target=target):
                signature(target)
                get_type_hints(target.__init__ if isinstance(target, type) else target)
        self.assertIs(
            get_type_hints(WebSocket.__init__)["transport"],
            IWebSocketTransport,
        )
        self.assertIs(get_type_hints(WebSocketMiddleware.handle)["socket"], WebSocket)
        self.assertIs(get_type_hints(McpTestClient.__init__)["app"], IContainer)
        self.assertIs(
            get_origin(get_type_hints(McpTestClient.stream)["return"]),
            AsyncIterator,
        )
