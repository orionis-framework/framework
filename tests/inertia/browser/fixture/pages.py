"""Declare native routes for real browser tests."""

# Orionis resolves route and schema annotations at runtime.
# ruff: noqa: TC001

import secrets

from orionis.auth.middleware.authenticate import AuthenticateSessionMiddleware
from orionis.http import Request, Response
from orionis.inertia import Inertia, defer, live, merge, scroll
from orionis.schemas import Schema
from orionis.schemas.constraints import MaxLength, MinLength
from orionis.schemas.fields import Field
from orionis.support.facades import Route


class Report(Schema):
    """Constrain a report title using the native request schema."""

    title: Field[str, MinLength(3), MaxLength(80)]


async def home(inertia: Inertia) -> Response:
    """Render the entry page.

    Parameters
    ----------
    inertia : Inertia
        Page service bound to the entry request.

    Returns
    -------
    Response
        The initial Home page.
    """
    return await inertia.render("Home")


async def reports(inertia: Inertia) -> Response:
    """Deliver a separate validation hint after the first render.

    Parameters
    ----------
    inertia : Inertia
        Page service used to defer the report hint.

    Returns
    -------
    Response
        The Reports page with a deferred title hint.
    """
    return await inertia.render(
        "Reports",
        {
            "hint": defer(lambda: "Enter a title with 3 to 80 characters."),
        },
    )


async def submit(payload: Report, inertia: Inertia) -> Response:
    """Acknowledge a valid submission without writing any business data.

    Parameters
    ----------
    payload : Report
        Validated report fields.
    inertia : Inertia
        Page service used to flash the confirmation.

    Returns
    -------
    Response
        A redirect to the reports page with a confirmation notice.
    """
    return inertia.flash("notice", f"Received: {payload.title}").redirect("/reports")


async def upload(request: Request, inertia: Inertia) -> Response:
    """Read multipart data through the production parser.

    Parameters
    ----------
    request : Request
        Multipart request containing the uploaded file.
    inertia : Inertia
        Page service used to report the upload.

    Returns
    -------
    Response
        A redirect carrying the uploaded file details in flash data.
    """
    form = await request.form()
    attachment = form.files["attachment"][0]
    message = f"Uploaded {attachment.size} bytes"
    return inertia.flash("notice", message).redirect("/reports")


async def activity(request: Request, inertia: Inertia) -> Response:
    """Expose two public pages of events with an independent live field.

    Parameters
    ----------
    request : Request
        Request selecting the activity batch.
    inertia : Inertia
        Page service used to render the scrolling activity feed.

    Returns
    -------
    Response
        The activity page with paginated events and live updates.
    """
    batch = 2 if request.queryParams.get("batch") == "2" else 1
    return await inertia.render(
        "Activity",
        {
            "cursor": scroll(
                {
                    "data": [{"id": batch}],
                    "currentPage": batch,
                    "previousPage": None if batch == 1 else 1,
                    "nextPage": 2 if batch == 1 else None,
                },
                page_name="batch",
                match_on="id",
            ),
            "totals": merge([{"id": 1, "count": batch}], match_on="id"),
            "revision": live(
                "pending",
                listeners=[
                    {
                        "channel": {"name": "activity", "type": "public"},
                        "events": ["changed"],
                    },
                ],
            ),
            "untouched": "server",
        },
    )


async def progress(request: Request, inertia: Inertia) -> Response:
    """Give this browser access to exactly one expiring progress channel.

    Parameters
    ----------
    request : Request
        Request whose session owns the progress subscription.
    inertia : Inertia
        Page service used to render the live activity state.

    Returns
    -------
    Response
        The activity page with a session-specific progress subscription.
    """
    session = request.state.session
    room = session.get("progress_room")
    if not room:
        # A public identifier, never the session ID or an authentication token.
        room = secrets.token_hex(12)
        session.put("progress_room", room)
    listeners = [
        {"channel": {"name": room, "type": "private"}, "events": ["changed"]},
    ]
    return await inertia.render(
        "Activity",
        {
            "cursor": {"data": []},
            "totals": [],
            "revision": live("pending", listeners=listeners),
            "untouched": live("server", listeners=listeners),
        },
    )


async def revoke(request: Request, inertia: Inertia) -> Response:
    """Revoke progress access without invalidating unrelated session data.

    Parameters
    ----------
    request : Request
        Request whose session holds the progress room.
    inertia : Inertia
        Page service used to return to the home page.

    Returns
    -------
    Response
        A home redirect after removing the session's progress room.
    """
    request.state.session.forget("progress_room")
    return inertia.redirect("/")


Route.get("/private-activity", progress)
Route.post("/revoke", revoke)
Route.get("/restricted", reports).middleware(AuthenticateSessionMiddleware)
Route.get("/activity", activity)
Route.get("/", home)
Route.get("/reports", reports)
Route.post("/reports", submit).pageForm(back="/reports", precognition=True)
Route.post("/upload", upload)
