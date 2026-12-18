"""Build a local, read-only Swagger UI site from verified distribution files."""

from contextlib import contextmanager, suppress
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator

_ASSETS = {
    "swagger-ui-bundle.js":
        "b164c5a22535e40dae08c00271674a67e437ec195098c55fcedf8ffac7ac3c88",
    "swagger-ui.css":
        "7eb9f5a125e4bc9b3f0b71869b66d1a3d7c501f972f53d44ef91c2ae6c5bda5e",
    "swagger-ui-bundle.js.LICENSE.txt":
        "37eb6e7e59aed57b2c1acf076574b818ea07b74265717e0bd67b59e0baf9abbb",
    "LICENSE":
        "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    "NOTICE":
        "0d20d1adef18aee3f40dd258172155521ce702ac445cb5f7b7d60ed32dad2fb2",
}
"""Allow only these SHA-256 digests from npm swagger-ui-dist 5.36.0."""

_INDEX = b"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="orionis-openapi-audience" content="__AUDIENCE__">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; base-uri 'none'; form-action 'none';
 script-src 'self'; style-src 'self'; connect-src 'self'; img-src data:">
<meta name="referrer" content="no-referrer">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>API reference</title>
<link rel="stylesheet" href="./swagger-ui.css">
<script defer src="./swagger-ui-bundle.js"></script>
<script defer src="./initializer.js"></script>
</head>
<body><main id="swagger-ui">Loading API reference...</main></body>
</html>
"""
"""Use a self-contained HTML shell without inline scripts or application data."""

_PAGES = {
    audience: _INDEX.replace(b"__AUDIENCE__", audience.encode("ascii"))
    for audience in ("internal", "public")
}
"""Recognize managed sites using exact shells with fixed audience markers."""

_INITIALIZER = b""""use strict";
async function loadReference() {
    const response = await fetch("./openapi.json", {
        mode: "same-origin", credentials: "same-origin", redirect: "error",
        cache: "no-store"
    });
    if (!response.ok) throw new Error("Missing contract");
    const spec = await response.json();
    const schemes = Object.entries(spec.components?.securitySchemes ?? {})
        .map(([name, scheme]) => name + " (" +
            (scheme.bearerFormat || scheme.scheme || scheme.in) + ")");
    SwaggerUIBundle({
        dom_id: "#swagger-ui",
        spec,
        supportedSubmitMethods: [],
        queryConfigEnabled: false,
        persistAuthorization: false,
        validatorUrl: "none",
        requestInterceptor: () => { throw new Error("Read-only reference"); },
        plugins: [() => ({
            components: {
                authorizeBtn: () => "Authentication: " + schemes.join(", "),
                authorizeOperationBtn: () => null
            },
            wrapComponents: {
                OperationSummaryPath: (Path, { React }) => props => {
                    const path = React.createElement(Path, props);
                    const rules = props.operationProps.get("security")?.toJS();
                    if (!rules?.length) return path;
                    const label = rules.map(
                        rule => Object.keys(rule).join(" + ") || "anonymous"
                    ).join(" or ");
                    return React.createElement(React.Fragment, null, path,
                        React.createElement("small", null, "Access: " + label));
                }
            }
        })]
    });
}
loadReference().catch(() => {
    document.getElementById("swagger-ui").textContent =
        "Cannot load the local OpenAPI document.";
});
"""
"""Read one same-origin document and disable submissions and authorization forms."""


def site_audience(target: Path) -> str | None:
    """Recognize the audience of an Orionis viewer by its fixed HTML shell.

    Parameters
    ----------
    target : pathlib.Path
        Candidate site directory.

    Returns
    -------
    str or None
        Audience of a managed viewer, otherwise None.
    """
    index = target / "index.html"
    if not index.is_file() or index.is_symlink():
        return None
    with index.open("rb") as stream:
        content = stream.read(len(_INDEX) + 1)
    return next((name for name, page in _PAGES.items() if page == content), None)


def _assemble(directory: Path, assets: Path, data: bytes, audience: str) -> None:
    """Verify and stage only known resources and the requested contract.

    Parameters
    ----------
    directory : pathlib.Path
        New private directory on the destination filesystem.
    assets : pathlib.Path
        Local Swagger UI distribution.
    data : bytes
        Validated JSON contract.
    audience : str
        Selected contract audience.

    Returns
    -------
    None
        Prepare all required files before touching an existing site.
    """
    if not assets.is_dir():
        message = "Missing local Swagger UI distribution."
        raise OSError(message)
    for filename, digest in _ASSETS.items():
        source = assets / filename
        if source.is_symlink() or not source.is_file():
            message = f"Expected a regular Swagger UI file for {filename}."
            raise OSError(message)
        with source.open("rb") as stream:
            content = stream.read(2 * 1024 * 1024)
        if sha256(content).hexdigest() != digest:
            message = f"Unexpected Swagger UI asset {filename}."
            raise OSError(message)
        (directory / filename).write_bytes(content)
    (directory / "index.html").write_bytes(_PAGES[audience])
    (directory / "initializer.js").write_bytes(_INITIALIZER)
    (directory / "openapi.json").write_bytes(data)


def _existing_site(target: Path, audience: str) -> bool:
    """Reject links, user-owned folders and unexpected files before replacement.

    Parameters
    ----------
    target : pathlib.Path
        Destination dedicated to this generated site.
    audience : str
        Audience allowed to refresh this site.

    Returns
    -------
    bool
        Whether a previous managed site must be retained for rollback.
    """
    if target.is_symlink() or target.is_junction():
        message = "Site destination must not be a link."
        raise OSError(message)
    if not target.exists():
        return False
    expected = {*_ASSETS, "index.html", "initializer.js", "openapi.json"}
    entries = list(target.iterdir())
    if (
        {entry.name for entry in entries} != expected
        or any(entry.is_symlink() or not entry.is_file() for entry in entries)
        or site_audience(target) != audience
        or (target / "initializer.js").stat().st_size != len(_INITIALIZER)
        or (target / "initializer.js").read_bytes() != _INITIALIZER
    ):
        message = "Refusing to replace an unmanaged site directory."
        raise OSError(message)
    return True


@contextmanager
def stage_site(
    assets: Path, output: Path, data: bytes, *, audience: str = "internal",
) -> Iterator[None]:
    """Install a complete site and retain the previous one through JSON promotion.

    Parameters
    ----------
    assets : pathlib.Path
        Local distribution containing the pinned JS, CSS, and notices.
    output : pathlib.Path
        Standalone JSON contract next to the dedicated site directory.
    data : bytes
        Exact UTF-8 contract bytes to serve from the generated site.
    audience : str
        Selected audience, also used to protect existing sites.

    Yields
    ------
    None
        Allow the caller to commit its JSON or raise to roll the site back.
    """
    target = output.with_name(f"{output.stem}-site")
    target.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    with TemporaryDirectory(dir=target.parent, ignore_cleanup_errors=True) as tmp:
        stage = Path(tmp)
        candidate = stage / "site"
        candidate.mkdir(mode=0o700)
        _assemble(candidate, assets, data, audience)
        # Keep recovery files outside the cleanup tree if rollback itself fails.
        backup = stage.with_suffix(".previous")
        previous = _existing_site(target, audience)
        if previous:
            target.rename(backup)
        try:
            candidate.rename(target)
            try:
                yield
            except BaseException:
                target.rename(candidate)
                raise
        except BaseException:
            if previous:
                backup.rename(target)
            raise
        if previous:
            # Both artifacts have committed. A locked backup is safe to retain.
            with suppress(OSError):
                backup.rename(stage / "previous")
