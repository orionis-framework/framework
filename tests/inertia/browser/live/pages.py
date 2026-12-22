"""Render authorized pages for an actual Inertia client."""

from orionis.http import Request, Response
from orionis.inertia import Inertia, live
from orionis.support.facades import Route
from rooms import member, revision, room_for


async def home(inertia: Inertia) -> Response:
    """Create an anonymous session and its CSRF cookie."""
    return await inertia.render("Home")


async def board(request: Request, inertia: Inertia) -> Response:
    """Recheck membership on full visits and partial reloads."""
    current = await member(request)
    if not current:
        return Response(status_code=403)
    connection, organization = current
    room = room_for(organization)
    channel = {
        "type": "private",
        "name": room,
        "params": {"connection": connection},
    }
    return await inertia.render(
        "Room",
        {
            "organization": organization.partition("/")[0],
            "revision": live(
                lambda: revision(room),
                listeners=[{"channel": channel, "events": ["changed"]}],
                throttle=500,
            ),
        },
    )


Route.get("/", home)
Route.get("/board", board)
