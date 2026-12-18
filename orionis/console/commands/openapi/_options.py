"""Validate command options before loading application routes."""

import os
import re
from dataclasses import dataclass
from ipaddress import IPv6Address
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from orionis.console.base.command import BaseCommand
    from orionis.foundation.contracts.application import IApplication


@dataclass(frozen=True, slots=True)
class ExportOptions:
    """Keep validated metadata and artifact paths fixed during one build."""

    audience: str
    """Choose internal routes or the public allowlist."""
    strict: bool
    """Escalate incomplete operations to errors."""
    title: str
    """Identify the API in the document."""
    api_version: str
    """Identify the application contract independently of Orionis."""
    server: str | None
    """Optional deployment prefix supplied by the operator."""
    output: Path
    """Absolute destination of the reviewable contract."""
    report: Path | None
    """Private diagnostics destination when requested."""
    check: bool
    """Compare the approved bytes without updating the contract."""
    assets: Path | None
    """Optional local Swagger UI distribution."""


def _server_url(value: str) -> str:
    """Allow a simple HTTP origin and prefix or an origin-relative path.

    Parameters
    ----------
    value : str
        Proposed server URL supplied at the command line.

    Returns
    -------
    str
        Unmodified URL without credentials, query, fragment, or path traversal.

    Raises
    ------
    ValueError
        If the server URL cannot be published as a literal deployment prefix.
    """
    message = "Use an HTTP(S) origin or /prefix without credentials or parameters."
    if not re.fullmatch(r"[a-zA-Z0-9./:_~\[\]-]+", value):
        raise ValueError(message)
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError:
        raise ValueError(message) from None
    if (
        not re.fullmatch(r"[/a-zA-Z0-9._~-]*", url.path)
        or {"..", "."}.intersection(url.path.split("/"))
    ):
        raise ValueError(message)
    if value.startswith("/") and not value.startswith("//"):
        return value
    if (
        url.scheme not in {"http", "https"}
        or not url.hostname
        or port == 0
        or url.netloc.endswith(":")
    ):
        raise ValueError(message)
    if ":" in url.hostname:
        try:
            IPv6Address(url.hostname)
        except ValueError:
            raise ValueError(message) from None
    elif any(
        not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
        for label in url.hostname.split(".")
    ):
        raise ValueError(message)
    return value


def _artifact_path(root: Path, name: str) -> Path:
    """Resolve explicit paths and contain relative destinations within the app.

    Parameters
    ----------
    root : pathlib.Path
        Application base directory.
    name : str
        Explicit output filename or local assets directory.

    Returns
    -------
    pathlib.Path
        Absolute application-relative or explicitly chosen path.
    """
    if "://" in name or name.startswith(("//", "\\\\")):
        message = "Choose a local path without a URL or network share."
        raise ValueError(message)
    path = Path(name)
    if path.name in {"", ".."} or not name.isprintable() or not name.strip():
        message = "Specify an output filename or an assets directory."
        raise ValueError(message)
    if os.name == "nt" and os.path.isreserved(path):
        message = "Choose a regular filesystem path."
        raise ValueError(message)
    if not path.is_absolute():
        if path.anchor or ".." in path.parts:
            message = "Use an absolute path for destinations outside the application."
            raise ValueError(message)
        path = root / path
        if not path.resolve().is_relative_to(root.resolve()):
            message = "Relative paths must remain within the application."
            raise ValueError(message)
    return path


def _metadata(value: str, option: str) -> str:
    """Require nonempty displayable API metadata.

    Parameters
    ----------
    value : str
        Metadata to include in the document.
    option : str
        Flag name for the diagnostic.

    Returns
    -------
    str
        Original value without surrounding whitespace.
    """
    if not value.strip() or not value.isprintable():
        message = f"Specify a nonempty printable value for {option}."
        raise ValueError(message)
    return value.strip()


def _check_destination(output: Path, directory: Path) -> None:
    """Keep audience-specific directories and generated viewer files separate.

    Parameters
    ----------
    output : pathlib.Path
        Explicit or default standalone JSON contract.
    directory : pathlib.Path
        Private directory reserved for the selected audience.

    Returns
    -------
    None
        Accept only a standalone contract outside the other audience's tree.
    """
    resolved = output.resolve()
    if (
        output.is_symlink()
        or output.is_junction()
        or resolved == directory / "report.json"
    ):
        message = "Choose a regular contract file separate from report.json."
        raise ValueError(message)
    other = "public" if directory.name == "internal" else "internal"
    reserved = directory.with_name(other)
    if output.is_relative_to(reserved) or resolved.is_relative_to(reserved):
        message = "Choose an output outside the other audience's private directory."
        raise ValueError(message)
    paired = resolved.with_name(f"{resolved.stem}-site")
    for folder in (paired, resolved, *resolved.parents):
        if not (folder / "initializer.js").is_file():
            continue
        from orionis.http.openapi.site import site_audience  # noqa: PLC0415

        owner = site_audience(folder)
        if owner is not None and (folder != paired or owner != directory.name):
            message = "Use a separate standalone contract and viewer for each audience."
            raise ValueError(message)


def parse_options(command: BaseCommand, app: IApplication) -> ExportOptions:
    """Collect flags and separate private diagnostics from the contract.

    Parameters
    ----------
    command : orionis.console.base.command.BaseCommand
        Command with parsed options.
    app : orionis.IApplication
        Source of application paths and name.

    Returns
    -------
    ExportOptions
        Validated build and comparison options.

    Raises
    ------
    ValueError
        For incompatible flags or invalid metadata.
    """
    audience = command.getArgument("audience", "internal")
    version = command.getArgument("api_version")
    check = command.getArgument("check", default=False)
    assets = command.getArgument("ui_assets")
    if audience not in {"internal", "public"}:
        message = "Choose --audience internal or public."
        raise ValueError(message)
    if audience == "public" and version is None:
        message = "Specify --api-version for a public contract."
        raise ValueError(message)
    if check and assets is not None:
        message = "Use --check without --ui-assets."
        raise ValueError(message)

    root = app.path("root")
    private = app.path("storage_app_private").resolve()
    directory = private / "openapi" / audience
    if directory.resolve() != directory:
        message = "Use a private OpenAPI directory without links."
        raise ValueError(message)
    report = directory / "report.json"
    dest = command.getArgument("output")
    output = (
        directory / "openapi.json" if dest is None else _artifact_path(root, dest)
    )
    _check_destination(output, directory)
    distribution = _artifact_path(root, assets) if assets is not None else None
    if distribution is not None and output.resolve().is_relative_to(
        distribution.resolve(),
    ):
        message = "Keep the contract outside the Swagger UI distribution."
        raise ValueError(message)
    title = command.getArgument("title")
    if title is None:
        title = (app.config("app.name") or "").strip() or "API"
    server = command.getArgument("server")
    return ExportOptions(
        audience=audience,
        strict=audience == "public" or command.getArgument("strict", default=False),
        title=_metadata(title, "--title"),
        api_version=_metadata("0.0.0" if version is None else version, "--api-version"),
        server=_server_url(server) if server is not None else None,
        output=output,
        report=report if command.getArgument("report", default=False) else None,
        check=check,
        assets=distribution,
    )
