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
    host=REDIS_HOST,
    port=REDIS_PORT,
    decode_responses=True,
    max_connections=20,
)


def room_for(organization: str) -> str:
    """Return a public room name independent of the session cookie.

    Parameters
    ----------
    organization : str
        Organization and cohort assigned to the browser.

    Returns
    -------
    str
        The room identifier derived from the test namespace and organization.
    """
    return uuid5(NAMESPACE_URL, f"{PREFIX}/{organization}").hex[:24]


def topic(room: str) -> str:
    """Isolate all Pub/Sub channels for this test run.

    Parameters
    ----------
    room : str
        Public identifier of the room to isolate.

    Returns
    -------
    str
        The Redis channel scoped to the run and room.
    """
    return f"{PREFIX}:updates:{room}"


def grant(connection: str) -> str:
    """Find a server-owned membership by test connection ID.

    Parameters
    ----------
    connection : str
        Server-issued connection identifier.

    Returns
    -------
    str
        The Redis key holding the connection's membership.
    """
    return f"{PREFIX}:grant:{connection}"


async def member(request: Request) -> tuple[str, str] | None:
    """Reject expired memberships and other organizations' channels.

    Parameters
    ----------
    request : Request
        Request carrying the session's connection identifier.

    Returns
    -------
    tuple[str, str] | None
        The connection and organization, or None for an invalid membership.
    """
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
    """Read authoritative state even after a disconnect.

    Parameters
    ----------
    room : str
        Public identifier of the room to query.

    Returns
    -------
    int
        The current revision, initially zero for an inactive room.
    """
    return int(await broker.get(topic(room)) or 0)
