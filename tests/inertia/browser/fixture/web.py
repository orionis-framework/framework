"""Restrict a finite progress stream to the browser session that started it."""

import json

from orionis.http import Request, Response, ServerSentEvent, response
from orionis.inertia.properties.listeners import event_payload
from orionis.support.facades import Route


async def private_progress(request: Request) -> Response:
    """Authorize each subscription independently, including reconnects.

    Parameters
    ----------
    request : Request
        Subscription request with a room identifier and session.

    Returns
    -------
    Response
        A private event stream or a forbidden response for an invalid room.
    """
    channel = request.queryParams.get("room")
    if not channel or channel != request.state.session.get("progress_room"):
        return Response(status_code=403)
    echo = event_payload(
        "changed",
        props={"untouched": "echo"},
        socket_id="browser-test",
    )
    # Deliver both subscribed values together. An omitted field schedules a
    # parallel partial reload that can race the client's batched history update.
    payload = event_payload(
        "changed",
        props={"revision": "finished", "untouched": "server"},
    )
    return response.eventStream(
        [
            ServerSentEvent(event="changed", data=json.dumps(echo)),
            ServerSentEvent(event="changed", data=json.dumps(payload)),
            ServerSentEvent(event="end", data="{}"),
        ],
        headers={"Cache-Control": "private, no-store"},
    )


Route.get("/progress", private_progress)
