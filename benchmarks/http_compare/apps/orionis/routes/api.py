"""
Register the public Orionis benchmark route at ``GET /``.

Use this handler for both ASGI and RSGI.
"""

from orionis.http import PlainTextResponse
from orionis.support.facades import Route


async def hello() -> PlainTextResponse:  # NOSONAR(S7503)
    """
    Serve the fixed greeting as bytes through Orionis.

    Returns
    -------
    PlainTextResponse
        A fresh response containing the eleven bytes of ``Hello World``.
    """
    return PlainTextResponse(b"Hello World")


Route.get("/", hello).public()
