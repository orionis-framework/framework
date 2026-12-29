"""
Serve the benchmark response through FastAPI's ASGI router.

Disable the documentation and schema endpoints for this single-route app.
"""

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse  # pyright: ignore[reportMissingImports]


async def hello() -> PlainTextResponse:  # NOSONAR(S7503)
    """
    Return the benchmark greeting from an asynchronous FastAPI handler.

    Returns
    -------
    PlainTextResponse
        A fresh response containing the text ``Hello World``.
    """
    return PlainTextResponse("Hello World")


def create_application() -> FastAPI:
    """
    Create a FastAPI application with documentation routes disabled.

    Returns
    -------
    FastAPI
        Application exposing only the benchmark route at ``GET /``.
    """
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.get("/")(hello)
    return app
