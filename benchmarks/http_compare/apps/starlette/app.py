"""
Serve the benchmark response through Starlette's ASGI router.

Register the root handler directly on the application router.
"""

from typing import TYPE_CHECKING
from starlette.applications import Starlette  # pyright: ignore[reportMissingImports]
from starlette.responses import PlainTextResponse  # pyright: ignore[reportMissingImports]
from starlette.routing import Route  # pyright: ignore[reportMissingImports]

if TYPE_CHECKING:
    from starlette.requests import Request  # pyright: ignore[reportMissingImports]


async def hello(_request: Request) -> PlainTextResponse:  # NOSONAR(S7503)
    """
    Return the same plain-text greeting for every request.

    Parameters
    ----------
    _request : Request
        Request supplied by Starlette for the root route.

    Returns
    -------
    PlainTextResponse
        A fresh response containing the text ``Hello World``.
    """
    return PlainTextResponse("Hello World")


def create_application() -> Starlette:
    """
    Register the benchmark handler on Starlette's root route.

    Returns
    -------
    Starlette
        Application serving the benchmark response at ``GET /``.
    """
    return Starlette(routes=[Route("/", hello, methods=["GET"])])
