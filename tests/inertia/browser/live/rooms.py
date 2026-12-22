"""Define disposable session membership and a separate topic per audience."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING
from uuid import NAMESPACE_URL, uuid5

from redis.asyncio import Redis

if TYPE_CHECKING:
    from orionis.http import Request

PREFIX = os.environ["LIVE_NAMESPACE"]
REDIS_HOST = "127.0.0.1"
REDIS_PORT = int(os.environ["LIVE_REDIS_PORT"])
# A single pool per worker. An open stream borrows one connection.
broker = Redis(
    host=REDIS_HOST, port=REDIS_PORT, decode_responses=True, max_connections=20,
)


def room_for(organization: str) -> str:
    """Return a public room name independent of the session cookie."""
    return uuid5(NAMESPACE_URL, f"{PREFIX}/{organization}").hex[:24]


def topic(room: str) -> str:
    """Isolate all Pub/Sub channels for this test run."""
    return f"{PREFIX}:updates:{room}"


def grant(connection: str) -> str:
    """Find a server-owned membership by test connection ID."""
    return f"{PREFIX}:grant:{connection}"


async def member(request: Request) -> tuple[str, str] | None:
    """Reject expired memberships and other organizations' channels."""
    connection = request.state.session.get("connection")
    if not connection:
        return None
    organization = await broker.get(grant(connection))
    if not organization:
        return None
    room = room_for(organization)
    if request.queryParams.get("room", room) != room:
        return None
    return connection, organization


async def revision(room: str) -> int:
    """Read authoritative state even after a disconnect."""
    return int(await broker.get(topic(room)) or 0)
