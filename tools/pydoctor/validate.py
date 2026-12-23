"""Reject incomplete API pages and broken local links before publication."""

from __future__ import annotations
import argparse
import json
import posixpath
import sys
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


def missing_artifacts(directory: Path) -> list[str]:
    """Return required publication files that are missing, empty or unreadable."""
    missing = []
    for name in (
        "index.html",
        "moduleIndex.html",
        "classIndex.html",
        "nameIndex.html",
        "all-documents.html",
        "objects.inv",
        "searchindex.json",
        "fullsearchindex.json",
        "robots.txt",
        "sitemap.xml",
    ):
        artifact = directory / name
        try:
            if artifact.is_file():
                with artifact.open("rb") as stream:
                    if stream.read(1):
                        continue
        except OSError:
            # A file can expose its metadata while its ACL prevents reading it.
            pass
        missing.append(name)
    return missing


class _Page(HTMLParser):
    """Collect navigation targets and documentation diagnostics from one page."""

    def __init__(self) -> None:
        """Initialize the HTML parser and per-page validation state.

        Returns
        -------
        None
            Prepare anchor, link and documentation-field collections.
        """
        super().__init__(convert_charrefs=True)
        self.identifiers: set[str] = set()
        self.links: set[str] = set()
        self.problems: set[str] = set()
        self.field_tables = 0

    def handleStarttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Read anchors, local references and visible documentation errors.

        Parameters
        ----------
        tag : str
            HTML element name.
        attrs : list[tuple[str, str or None]]
            Attributes supplied by the standard HTML parser.

        Returns
        -------
        None
            Record identifiers, links and incomplete documentation markers.
        """
        attributes = dict(attrs)
        identifier = attributes.get("id")
        if identifier:
            self.identifiers.add(identifier)
        if tag == "a":
            name = attributes.get("name")
            if name:
                self.identifiers.add(name)
            href = attributes.get("href")
            if href:
                self.links.add(href)
        classes = set((attributes.get("class") or "").split())
        self.problems.update(
            classes
            & {
                "undocumented",
                "rst-system-message",
                "rst-problematic",
            },
        )
        self.field_tables += "fieldTable" in classes

    handle_starttag = handleStarttag


@cache
def _local_target(directory: str, href: str) -> tuple[str, str] | None:
    """Normalize a local URL without repeated filesystem operations.

    Parameters
    ----------
    directory : str
        Relative directory containing the referring page.
    href : str
        HTML reference to classify and decode.

    Returns
    -------
    tuple[str, str] or None
        Relative path and fragment, or None for an external reference.
    """
    url = urlsplit(href)
    if url.scheme or url.netloc:
        return None
    path = unquote(url.path)
    if not path:
        return "", unquote(url.fragment)
    if path.startswith("/"):
        target = posixpath.normpath(path.lstrip("/"))
    else:
        target = posixpath.normpath(posixpath.join(directory, path))
    if path.endswith("/"):
        target = posixpath.join(target, "index.html")
    return target, unquote(url.fragment)


def validate_site(  # NOSONAR
    directory: Path,
    *,
    published: bool = False,
) -> dict[str, object]:
    """Inspect the complete generated site before replacing published files.

    Parameters
    ----------
    directory : pathlib.Path
        Root of a completed pydoctor HTML build.
    published : bool, optional
        Also require the final search, inventory and crawler files.

    Returns
    -------
    dict[str, object]
        Page and API counts, plus any broken links or incomplete fields.
    """
    files = {
        path.relative_to(directory).as_posix(): path
        for path in directory.rglob("*")
        if path.is_file()
    }
    pages = {}
    missing = missing_artifacts(directory) if published else []
    errors = [
        f"Missing, empty or unreadable documentation artifact: {name}"
        for name in missing
    ]
    for name, path in files.items():
        if path.suffix != ".html":
            continue
        page = _Page()
        try:
            content = path.read_text(encoding="utf-8")
        except OSError as error:
            errors.append(f"Cannot read documentation page {name}: {error}")
            continue
        page.feed(content)
        pages[name] = page
        errors.extend(f"{name}: {problem}" for problem in sorted(page.problems))
    if not pages:
        errors.append("The site contains no HTML pages.")
    for name, page in pages.items():
        for href in sorted(page.links):
            local = _local_target(posixpath.dirname(name), href)
            if local is None:
                continue
            target, fragment = local
            target = target or name
            if target not in files:
                errors.append(f"{name}: missing local file {href}")
            elif (
                fragment
                and target in pages
                and fragment not in pages[target].identifiers
            ):
                errors.append(f"{name}: missing local anchor {href}")
    inventory = pages.get("all-documents.html")
    return {
        "html_pages": len(pages),
        "api_objects": sum(
            identifier == "orionis" or identifier.startswith("orionis.")
            for identifier in inventory.identifiers
        )
        if inventory
        else 0,
        "numpy_field_tables": sum(page.field_tables for page in pages.values()),
        "errors": errors,
    }


def main() -> int:
    """Validate a generated site passed on the command line.

    Returns
    -------
    int
        Zero for a complete site, or one when any validation check fails.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--published",
        action="store_true",
        help="Check final publication files.",
    )
    options = parser.parse_args()
    report = validate_site(options.directory, published=options.published)
    sys.stdout.write(json.dumps(report, indent=2) + "\n")
    return int(bool(report["errors"]))


if __name__ == "__main__":
    sys.exit(main())
