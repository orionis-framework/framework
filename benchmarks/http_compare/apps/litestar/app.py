"""
Serve the benchmark response through Litestar's ASGI router.

Register the plain-text handler without generating an OpenAPI schema.
"""

from litestar import Litestar, MediaType, Response, get  # pyright: ignore[reportMissingImports]


async def hello() -> Response[str]:  # NOSONAR(S7503)
    """
    Return the benchmark greeting with Litestar's text media type.

    Returns
    -------
    Response[str]
        A fresh plain-text response containing ``Hello World``.
    """
    return Response("Hello World", media_type=MediaType.TEXT)


def create_application() -> Litestar:
    """
    Register the root handler with OpenAPI generation disabled.

    Returns
    -------
    Litestar
        Application serving the benchmark response at ``GET /``.
    """
    return Litestar(
        route_handlers=[get("/", media_type=MediaType.TEXT)(hello)],
        openapi_config=None,
    )
