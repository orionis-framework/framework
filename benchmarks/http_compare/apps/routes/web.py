from orionis.http import PlainTextResponse
from orionis.support.facades import Route


async def hello() -> PlainTextResponse:  # NOSONAR(S7503)
    """Return the fixed bytes in a separate plain-text response per request."""
    return PlainTextResponse(b"Hello World")


Route.get("/", hello).public()
