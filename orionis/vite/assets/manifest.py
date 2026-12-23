"""Read bounded manifests and validate files for Jinja and Inertia."""

from __future__ import annotations

import json
import os
from itertools import chain
from stat import S_ISREG
from typing import TYPE_CHECKING
from orionis.foundation.config.vite.validation import is_relative_path
from orionis.vite.assets.files import inside_project

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


class ViteError(ValueError):
    """Report an invalid asset path or an unusable Vite manifest."""


_MAX_MANIFEST_BYTES = 8 * 1024 * 1024
"""Maximum size in bytes of the Vite manifest read at startup."""


def relative_path(value: object) -> str:
    """
    Require an unambiguous relative Vite path without URL controls.

    Parameters
    ----------
    value : object
        Candidate path relative to the application or build directory.

    Returns
    -------
    str
        The original path after validation of every segment.

    Raises
    ------
    ValueError
        If the path is ambiguous, absolute or contains URL controls.
    """
    if not isinstance(value, str) or not is_relative_path(value):
        msg = "Expected a relative POSIX asset path within the build."
        raise ViteError(msg)
    return value


def unique_fields(fields: list[tuple[str, object]]) -> dict[str, object]:
    """Require unique JSON keys in each manifest object.

    Parameters
    ----------
    fields : list[tuple[str, object]]
        Properties in their original order, including any duplicates.

    Returns
    -------
    dict[str, object]
        Unambiguous metadata for the entry or chunk.

    Raises
    ------
    ValueError
        If duplicate fields would silently replace a manifest value.
    """
    obj = dict(fields)
    if len(obj) != len(fields):
        msg = "Duplicate key in Vite JSON document."
        raise ViteError(msg)
    return obj


def _list(chunk: dict, key: str) -> list[str]:
    """
    Reject malformed manifest edges and lists of output files.

    Parameters
    ----------
    chunk : dict
        Manifest entry describing one output chunk.
    key : str
        Name of the field containing files or import references.

    Returns
    -------
    list[str]
        The field's strings in manifest order, or an empty list when the
        field is absent.
    """
    values = chunk.get(key, [])
    if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
        msg = "Invalid Vite chunk metadata."
        raise ViteError(msg)
    return values


def _validate_output(build: Path, name: str) -> None:
    """Check that a public asset resolves to a file within the build directory.

    Parameters
    ----------
    build : Path
        Resolved root of the deployed frontend.
    name : str
        Safe relative path from the Vite manifest.

    Returns
    -------
    None
        Validation leaves the manifest and asset unchanged.

    Raises
    ------
    ValueError
        If the asset is missing, linked or resolves outside the build.
    """
    path = inside_project(build, build / name)
    msg = "Vite assets must be regular files inside the build directory."
    try:
        details = path.stat(follow_symlinks=False)
    except OSError as exc:
        raise ViteError(msg) from exc
    if not S_ISREG(details.st_mode) or details.st_nlink != 1:
        raise ViteError(msg)


def _chunk_outputs(chunk: dict) -> Iterator[str]:
    """Validate and enumerate a chunk's output paths.

    Parameters
    ----------
    chunk : dict
        Manifest entry containing a primary file and optional styles and assets.

    Yields
    ------
    str
        Safe release-relative file name.
    """
    css = _list(chunk, "css")
    if any(not path.lower().endswith(".css") for path in css):
        msg = "Vite stylesheets must be CSS files."
        raise ViteError(msg)
    for path in chain((chunk.get("file"),), css, _list(chunk, "assets")):
        name = relative_path(path)
        if name.startswith(".") or "/." in name:
            msg = "Vite outputs must not reference hidden files or directories."
            raise ViteError(msg)
        yield name


def validate_outputs(build: Path | None, chunks: dict) -> frozenset[str]:
    """
    Verify each static and lazy output once without following redirects.

    Parameters
    ----------
    build : Path or None
        Browser files to verify locally, or None for a public disk or CDN.
    chunks : dict
        Manifest entries indexed by their Vite keys.

    Returns
    -------
    frozenset[str]
        Exact release-relative names of every verified output.

    Raises
    ------
    ValueError
        If a chunk is malformed, an output is missing or unsafe,
        or an import cannot be resolved.
    """
    seen: set[str] = set()
    for chunk in chunks.values():
        if not isinstance(chunk, dict):
            msg = "Invalid Vite manifest chunk."
            raise ViteError(msg)
        seen.update(_chunk_outputs(chunk))
        for key in chain(_list(chunk, "imports"), _list(chunk, "dynamicImports")):
            if key not in chunks:
                msg = "Missing manifest chunk referenced by a Vite import."
                raise ViteError(msg)
    if build is not None:
        for name in seen:
            _validate_output(build, name)
    return frozenset(seen)


def read_manifest(path: Path, *, max_bytes: int | None = None) -> tuple[bytes, dict]:
    """Read a Vite or npm manifest without duplicate fields or excessive input.

    Parameters
    ----------
    path : pathlib.Path
        Manifest path validated against its application or public disk.
    max_bytes : int or None, optional
        Project metadata limit or None for the Vite output manifest limit.

    Returns
    -------
    tuple[bytes, dict]
        Original document bytes and decoded metadata.

    Raises
    ------
    FileNotFoundError
        If the manifest is missing or not a regular file.
    ViteError
        If the document is linked, oversized or cannot be decoded.
    """
    limit = _MAX_MANIFEST_BYTES if max_bytes is None else max_bytes
    if limit < 1:
        msg = "The manifest byte limit must be positive."
        raise ValueError(msg)
    if not path.is_file(follow_symlinks=False):
        raise FileNotFoundError(path)
    with path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not S_ISREG(info.st_mode) or info.st_nlink != 1:
            msg = f"{path.name} must be a regular file without links."
            raise ViteError(msg)
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        msg = f"{path.name} exceeds its byte limit."
        raise ViteError(msg)
    try:
        chunks = json.loads(raw, object_pairs_hook=unique_fields)
    except ViteError:
        raise
    except (ValueError, RecursionError) as exc:
        msg = f"Invalid JSON in {path.name}."
        raise ViteError(msg) from exc
    if not isinstance(chunks, dict):
        msg = f"{path.name} must be an object."
        raise ViteError(msg)
    return raw, chunks
