"""Generate private diagnostics and atomically store validated JSON artifacts."""

import os
from contextlib import nullcontext
from json import dumps
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING
from orionis.console.commands.openapi._options import ExportOptions, parse_options
from orionis.http.openapi.builder import build_document

if TYPE_CHECKING:
    from orionis.console.base.command import BaseCommand
    from orionis.foundation.contracts.application import IApplication
    from orionis.http.routes.loader import RouteLoader


def _encode(data: dict) -> bytes:
    """Serialize canonical UTF-8 JSON with a final newline.

    Parameters
    ----------
    data : dict
        Fully constructed contract or diagnostic report.

    Returns
    -------
    bytes
        Deterministic JSON bytes with LF line endings on all platforms.
    """
    text = dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2)
    return (text + "\n").encode("utf-8")


def _write(path: Path, content: bytes) -> None:
    """Replace an artifact only after the complete file reaches disk.

    Parameters
    ----------
    path : pathlib.Path
        Destination of the contract or report.
    content : bytes
        Validated JSON encoding.

    Returns
    -------
    None
        Keep the previous destination intact on failure.
    """
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        message = "Expected a regular file."
        raise OSError(message)
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as temporary:
        temporary.write(content)
        temporary.flush()
        os.fsync(temporary.fileno())
        temporary.close()
        Path(temporary.name).replace(path)


def _matches(path: Path, content: bytes) -> bool:
    """Compare the reference with a bounded read and no directory creation.

    Parameters
    ----------
    path : pathlib.Path
        Approved contract path.
    content : bytes
        Regenerated contract.

    Returns
    -------
    bool
        True only for a byte-identical existing contract.
    """
    try:
        if path.exists() and not path.is_file():
            message = "Expected a regular reference file."
            raise OSError(message)
        with path.open("rb") as stream:
            return stream.read(len(content) + 1) == content
    except FileNotFoundError:
        return False


def _summarize(command: BaseCommand, report: dict) -> None:
    """Show actionable diagnostics and separate selection and exclusion counts.

    Parameters
    ----------
    command : orionis.console.base.command.BaseCommand
        Command writing plain text to the terminal.
    report : dict
        Private build report.

    Returns
    -------
    None
        Print diagnostics without echoing request data.
    """
    excluded = ", ".join(
        f"{name}={count}" for name, count in sorted(report["excluded"].items())
    )
    command.writeLine(f"Selected {report['selected']}. Excluded {excluded or '0'}.")
    for item in report["diagnostics"]:
        fields = (
            "code", "severity", "method", "path", "origin", "message", "hint",
        )
        line = " ".join(str(item[k]) for k in fields if item.get(k))
        command.writeLine("".join(c for c in line if c.isprintable()))


def _save(options: ExportOptions, data: bytes) -> None:
    """Commit the JSON and roll back an optional site if replacement fails.

    Parameters
    ----------
    options : ExportOptions
        Validated artifact destinations.
    data : bytes
        Canonical contract encoding.

    Returns
    -------
    None
        Store the JSON and any requested static site.
    """
    if options.assets is None:
        site = nullcontext()
    else:
        from orionis.http.openapi.site import stage_site  # noqa: PLC0415

        site = stage_site(
            options.assets, options.output, data, audience=options.audience,
        )
    with site:
        _write(options.output, data)


def export_routes(
    command: BaseCommand,
    app: IApplication,
    route_loader: RouteLoader,
) -> int:
    """Compute exactly one contract from the compiled application routes.

    Parameters
    ----------
    command : orionis.console.base.command.BaseCommand
        Export command and output channel.
    app : orionis.IApplication
        Application whose paths and configuration apply.
    route_loader : orionis.http.routes.loader.RouteLoader
        Provider of the compiled route snapshot.

    Returns
    -------
    int
        CLI status for success, contract errors, invalid arguments or I/O errors.
    """
    try:
        options = parse_options(command, app)
    except ValueError as error:
        command.error(str(error), timestamp=False)
        return 2
    except OSError:
        command.error("Cannot resolve OpenAPI paths.", timestamp=False)
        return 3
    try:
        result = build_document(
            route_loader.load(),
            app=app,
            audience=options.audience,
            strict=options.strict,
            title=options.title,
            api_version=options.api_version,
            server=options.server,
        )
    except Exception as error:  # noqa: BLE001
        # Application imports may raise arbitrary exceptions containing secrets.
        message = f"OpenAPI loading failed ({type(error).__name__})."
        command.error(message, timestamp=False)
        return 3

    report = result.report
    failed = result.has_errors
    try:
        data = b"" if failed else _encode(result.document)
        if not failed and options.check and not _matches(options.output, data):
            failed = True
            counts = report["by_code"]
            counts["OAS008"] = counts.get("OAS008", 0) + 1
            report["diagnostics"].append({
                "code": "OAS008", "severity": "error", "method": "", "path": "",
                "origin": "--check", "message": "Missing or outdated contract.",
                "hint": "Review the changes and regenerate without --check.",
            })
        _summarize(command, report)
        if options.report is not None:
            _write(options.report, _encode(report))
        if not failed and not options.check:
            _save(options, data)
    except (TypeError, ValueError, OverflowError):
        command.error("OAS007 Invalid OpenAPI JSON data.", timestamp=False)
        return 1
    except OSError:
        command.error(
            "Cannot access OpenAPI files. Check paths, permissions and any "
            "requested swagger-ui-dist 5.36.0 files.",
            timestamp=False,
        )
        return 3
    if not failed:
        action = "Verified" if options.check else "Wrote"
        command.writeLine(f"{action} {options.output}")
    return int(failed)
