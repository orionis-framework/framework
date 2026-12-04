"""Read a bundled agent guide with the selected project interpreter."""

import argparse
import sys
from importlib.metadata import PackageNotFoundError, version
from importlib.resources import files


def main() -> None:
    """Write the installed release, resource origin and requested Markdown to stdout.

    Returns
    -------
    None
        Write the guide to the caller's output stream in UTF-8.

    Raises
    ------
    SystemExit
        If the interpreter lacks distribution metadata or the guide cannot be read.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", nargs="?", default="INDEX.md", metavar="NAME.md")
    name = parser.parse_args().document
    try:
        release = version("orionis")
    except PackageNotFoundError:
        parser.error(f"Orionis is not installed for {sys.executable}.")

    root = files("orionis.guidelines")
    try:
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
