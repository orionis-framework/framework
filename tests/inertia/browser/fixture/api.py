"""Include an ordinary API route in the mixed application."""

import json
from orionis.http import Response, ServerSentEvent, response
from orionis.inertia.properties.listeners import event_payload
from orionis.support.facades import Route


async def ordinary() -> Response:
    """Return ordinary JSON even under a page negotiation header.

    Returns
    -------
    Response
        A JSON response independent of the Inertia visit headers.
    """
    return response.json({"api": True})


async def stream() -> Response:
    """Send one public event that also attempts to overwrite an unrelated field.

    Returns
    -------
    Response
        An event stream containing both subscribed and unrelated updates.
    """
    payload = event_payload(
        "changed",
        props={"revision": "delivered", "untouched": "unexpected"},
    )
    return response.eventStream(
        [
            ServerSentEvent(
                event="changed",
                data=json.dumps(payload),
            ),
        ],
    )


Route.get("/stream", stream)
Route.get("/api/status", ordinary)
