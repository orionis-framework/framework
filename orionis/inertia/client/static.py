"""Deliver only the development outputs declared by the application manifest."""

from __future__ import annotations

from stat import S_ISREG
from typing import TYPE_CHECKING
from orionis.http.responses import FileResponse, Response

if TYPE_CHECKING:
    from pathlib import Path

_MEDIA = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
}
"""Restrict local delivery to known browser formats regardless of OS settings."""


def file_response(path: Path, condition: str) -> Response:
    """Recheck a declared file and prepare a conditional response off the event loop.

    Parameters
    ----------
    path : pathlib.Path
        Exact absolute build path selected from the immutable catalogue.
    condition : str
        Value of the request's If-None-Match header.

    Returns
    -------
    orionis.http.Response
        File response, cache validation result or generic missing-file response.
    """
    media = _MEDIA.get(path.suffix.lower())
    try:
        if not media or path.resolve(strict=True) != path:
            return Response(status_code=404)
        info = path.stat(follow_symlinks=False)
        if not S_ISREG(info.st_mode) or info.st_nlink != 1:
            return Response(status_code=404)
        tag = f'"{info.st_mtime_ns:x}-{info.st_size:x}-{info.st_ino:x}"'
        headers = {
            "ETag": f"W/{tag}",
            "Cache-Control": "no-cache",
            "X-Content-Type-Options": "nosniff",
        }
        if media == "image/svg+xml":
            headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
        if condition.strip() == "*" or any(
            token.strip().removeprefix("W/") == tag for token in condition.split(",")
        ):
            return Response(status_code=304, headers=headers)
        return FileResponse(path, media_type=media, headers=headers)
    except OSError, ValueError:
        # A rebuild can replace the file after startup validation.
        return Response(status_code=404)
