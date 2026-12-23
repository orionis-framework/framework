"""Exercise Redis Pub/Sub with Orionis SSE and session authorization."""

import json
import os
import secrets
from collections.abc import AsyncIterator  # noqa: TC003

from orionis.http import Request, Response, ServerSentEvent, response
from orionis.inertia.properties.listeners import event_payload
from orionis.support.facades import Route
from rooms import PREFIX, broker, grant, member, room_for, topic

# Disposable seats only. The caller cannot supply a user or organization.
SEATS = ("North", "North", "South", "South")
BURST = 12


async def enter(request: Request) -> Response:
    """Assign a seat in the isolated test run.

    Parameters
    ----------
    request : Request
        Request whose session receives the seat assignment.

    Returns
    -------
    Response
        The assigned organization and worker or a conflict for a repeated join.
    """
    session = request.state.session
    if session.has("connection"):
        return Response(status_code=409)
    position = await broker.incr(f"{PREFIX}:seat")
    cohort, seat = divmod(position - 1, len(SEATS))
    organization = f"{SEATS[seat]}/{cohort}"
    connection = secrets.token_hex(16)
    await broker.set(grant(connection), organization, ex=300)
    session.put("connection", connection)
    return response.json({"worker": os.getpid(), "organization": SEATS[seat]})


async def status(request: Request) -> Response:
    """Count actual subscribers on this member's topic only.

    Parameters
    ----------
    request : Request
        Request identifying the member's session.

    Returns
    -------
    Response
        The room's subscriber count or a denial for an inactive membership.
    """
    current = await member(request)
    if not current:
        return Response(status_code=403)
    counts = await broker.pubsub_numsub(topic(room_for(current[1])))
    return response.json({"subscribers": counts[0][1], "worker": os.getpid()})


async def publish(request: Request) -> Response:
    """Authorize each update using server-owned membership and sender identity.

    Parameters
    ----------
    request : Request
        Member request carrying the update to publish.

    Returns
    -------
    Response
        The resulting revision and worker or an access denial.
    """
    current = await member(request)
    if not current:
        return Response(status_code=403)
    connection, organization = current
    channel = topic(room_for(organization))
    action = request.queryParams.get("action", "update")
    if action == "leave":
        await broker.delete(grant(connection))
        request.state.session.forget("connection")
        await broker.publish(channel, json.dumps({"revoke": connection}))
        return Response(status_code=204)
    if action == "interrupt":
        # Miss one change during disconnection. The client must refresh on return.
        await broker.incr(channel)
        await broker.publish(channel, json.dumps({"drop": connection}))
        return Response(status_code=204)
    if action not in {"update", "burst"}:
        return Response(status_code=400)
    count = BURST if action == "burst" else 1
    value = await broker.incrby(channel, count)
    packet = json.dumps(
        {
            "sender": connection,
            "revision": value if action == "update" else None,
        },
    )
    async with broker.pipeline(transaction=False) as pipeline:
        for _ in range(count):
            pipeline.publish(channel, packet)
        await pipeline.execute()
    return response.json({"revision": value, "worker": os.getpid()})


async def listen(connection: str, organization: str) -> AsyncIterator[ServerSentEvent]:
    """Recheck recipients and senders before projecting one authorized value.

    Parameters
    ----------
    connection : str
        Connection whose grant authorizes the subscription.
    organization : str
        Organization that owns the subscribed room.

    Yields
    ------
    ServerSentEvent
        An authorized update for the current subscriber.
    """
    channel = topic(room_for(organization))
    async with broker.pubsub(ignore_subscribe_messages=True) as stream:
        await stream.subscribe(channel)
        yield ServerSentEvent(retry=250, comment="connected")
        while True:
            message = await stream.get_message(timeout=0.5)
            if await broker.get(grant(connection)) != organization:
                yield ServerSentEvent(event="end", data="{}")
                return
            if not message:
                yield ServerSentEvent(comment="keepalive")
                continue
            packet = json.loads(message["data"])
            if packet.get("drop") == connection:
                return
            sender = packet.get("sender")
            if not sender or await broker.get(grant(sender)) != organization:
                continue
            value = packet["revision"]
            payload = event_payload(
                "changed",
                props={} if value is None else {"revision": value},
                socket_id=sender,
            )
            yield ServerSentEvent(event="changed", data=json.dumps(payload))


async def subscribe(request: Request) -> Response:
    """Authorize subscriptions and reconnects using the server-side session.

    Parameters
    ----------
    request : Request
        Stream request carrying the room name and session cookie.

    Returns
    -------
    Response
        A private stream or a forbidden response for an invalid subscription.
    """
    current = await member(request)
    if not current or not request.queryParams.get("room"):
        return Response(status_code=403)
    return response.eventStream(
        listen(*current),
        headers={"Cache-Control": "private, no-store"},
    )


Route.post("/enter", enter)
Route.post("/publish", publish)
Route.get("/status", status)
Route.get("/progress", subscribe)
