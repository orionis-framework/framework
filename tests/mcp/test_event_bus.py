# ruff: noqa: ANN201, PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Verify event delivery and listener cleanup."""

import asyncio
from orionis.mcp.protocol.requests import SubscriptionFilter
from orionis.mcp.subscriptions.event_bus import InMemoryMcpEventBus
from orionis.test import TestCase

_TOOLS = "notifications/tools/list_changed"
_RESOURCE = "notifications/resources/updated"


class TestEventBus(TestCase):
    """Verify that listeners and producers are released with their requests."""

    async def testFilterAndCoalescing(self):
        """Coalesce duplicates and ignore events outside the explicit filter.

        Returns
        -------
        None
            No return value.
        """
        bus = InMemoryMcpEventBus(buffer_size=1)
        stream = bus.listen(type(self), SubscriptionFilter(toolsListChanged=True))
        await bus.publish(type(self), _TOOLS)
        await bus.publish(type(self), _TOOLS)
        await bus.publish(type(self), _RESOURCE, "docs://x")
        self.assertEqual(await anext(stream), (_TOOLS, None))
        await stream.aclose()
        self.assertEqual(bus.listenerCount, 0)

    async def testOverflowClosesInsteadOfLosingEvents(self):
        """Verify that a full buffer signals closure so clients can refresh state.

        Returns
        -------
        None
            Fail unless the operation raises ``StopAsyncIteration``.
        """
        bus = InMemoryMcpEventBus(buffer_size=1)
        stream = bus.listen(
            type(self),
            SubscriptionFilter(resourceSubscriptions=("docs://a", "docs://b")),
        )
        await bus.publish(type(self), _RESOURCE, "docs://a")
        await bus.publish(type(self), _RESOURCE, "docs://b")
        with self.assertRaises(StopAsyncIteration):
            await anext(stream)
        self.assertEqual(bus.listenerCount, 0)

    async def testCancelReleasesListener(self):
        """Verify that cancellation while idle releases the request's registration.

        Returns
        -------
        None
            Fail unless the operation raises ``asyncio.CancelledError``.
        """
        bus = InMemoryMcpEventBus()
        stream = bus.listen(type(self), SubscriptionFilter())
        task = asyncio.create_task(anext(stream))
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(bus.listenerCount, 0)

    async def testShutdownAndUnstartedClose(self):
        """Verify that even iterators never started by the transport can be cleaned up.

        Returns
        -------
        None
            Fail unless the operation raises ``StopAsyncIteration``.
        """
        bus = InMemoryMcpEventBus()
        unused = bus.listen(type(self), SubscriptionFilter())
        await unused.aclose()
        stream = bus.listen(type(self), SubscriptionFilter())
        await bus.shutdown()
        with self.assertRaises(StopAsyncIteration):
            await anext(stream)
        self.assertEqual(bus.listenerCount, 0)
