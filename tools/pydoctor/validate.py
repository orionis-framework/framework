"""
Validate generated API pages and their local links.

Use ``--published`` to check the final site artifacts as well.
"""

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
    """
    Find missing, empty or unreadable publication files.

    Parameters
    ----------
    directory : pathlib.Path
        Root of the generated documentation site.

    Returns
    -------
    list[str]
        Names of required files that fail the readability or content check.
    """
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
    """
    Collect links, anchors and documentation diagnostics from one HTML page.

    Attributes
    ----------
    identifiers : set[str]
        Element IDs and named anchors available as fragment targets.
    links : set[str]
        Distinct link destinations found in anchor elements.
    problems : set[str]
        CSS classes marking missing or malformed documentation.
    field_tables : int
        Number of rendered documentation field tables.
    """

    def __init__(self) -> None:
        """
        Initialize the HTML parser and per-page validation state.

        Returns
        -------
        None
            Start with empty collections and a zero field-table count.
        """
        super().__init__(convert_charrefs=True)
        self.identifiers: set[str] = set()
        self.links: set[str] = set()
        self.problems: set[str] = set()
        self.field_tables = 0

    def handleStarttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """
        Record navigation targets and Pydoctor markers from an opening tag.

        Parameters
        ----------
        tag : str
            HTML element name.
        attrs : list[tuple[str, str | None]]
            Attribute names and values supplied by the HTML parser.

        Returns
        -------
        None
            Update the page collections and count any field table.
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
    """
    Resolve a local link relative to its source page or the site root.

    Parameters
    ----------
    directory : str
        Relative directory containing the referring page.
    href : str
        HTML reference to classify and decode.

    Returns
    -------
    tuple[str, str] or None
        Decoded site-relative path and fragment, or None for an external URL.
        An empty path refers to the current page.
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
    """
    Check generated pages for broken links and documentation errors.

    Parameters
    ----------
    directory : pathlib.Path
        Root of a completed pydoctor HTML build.
    published : bool, optional
        Also require the final publication artifacts. Defaults to False.

    Returns
    -------
    dict[str, object]
        Counts of HTML pages, API objects and NumPy field tables, plus a
        list of validation errors.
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
    """
    Validate the requested site and write its JSON report to standard output.

    Returns
    -------
    int
        Zero if all checks pass, or one if the report contains errors.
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
