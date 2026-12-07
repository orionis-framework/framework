"""Read bundled Orionis guides and component docs with the project interpreter."""

import argparse
import re
import sys
from importlib.metadata import PackageNotFoundError, version
from importlib.resources import files

_DOC_PATH = re.compile(
    r"[a-z_][a-z0-9_]*/docs/(?:[\w-]+(?:\.[\w-]+)*/)*"
    r"(?:[\w-]+(?:\.[\w-]+)*\.md|llms\.txt)",
    flags=re.ASCII,
)
"""Match package-relative Markdown and ``llms.txt`` paths under ``MODULE/docs/``."""


def main() -> None:
    """
    Write the installed release, resource origin and requested document to stdout.

    Returns
    -------
    None
        Write the document to the caller's output stream in UTF-8.

    Raises
    ------
    SystemExit
        If the interpreter lacks metadata or the document cannot be read.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "document",
        nargs="?",
        default="INDEX.md",
        metavar="DOCUMENT",
        help="guide filename or MODULE/docs/PATH (default: %(default)s)",
    )
    name = parser.parse_args().document
    try:
        release = version("orionis")
    except PackageNotFoundError:
        parser.error(f"Orionis is not installed for {sys.executable}.")

    component_doc = "/" in name
    root = files("orionis" if component_doc else "orionis.guidelines")
    try:
        if component_doc:
            if not _DOC_PATH.fullmatch(name):
                parser.error(
                    f"Invalid documentation path {name!r}; use MODULE/docs/PATH.",
                )
            resource = root.joinpath(*name.split("/"))
            if not resource.is_file():
                parser.error(f"Orionis {release} has no document {name!r} in {root}.")
        else:
            guides = {
                item.name: item
                for item in root.iterdir()
                if item.name.endswith(".md") and item.is_file()
            }
            if name not in guides:
                available = ", ".join(sorted(guides)) or "(none)"
                parser.error(
                    f"Orionis {release} has no guide {name!r} in {root}. "
                    f"Available guides: {available}.",
                )
            resource = guides[name]
        content = resource.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        parser.error(f"Cannot read {name!r} from Orionis {release} at {root}: {error}")
    sys.stdout.buffer.write(f"Orionis {release} | {resource}\n\n{content}".encode())


if __name__ == "__main__":
    main()
