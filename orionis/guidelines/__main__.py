"""
Read bundled Orionis guides and component docs with the project interpreter.

Run without arguments for the source map. Use AGENT_SETUP.md for client setup.
"""

from __future__ import annotations

import argparse
import re
import sys
from importlib.resources import files
from typing import TYPE_CHECKING
from orionis.guidelines.operations import operation
from orionis.guidelines.search import find, safe_resource
from orionis.metadata import VERSION

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable

_DOC_PATH = re.compile(
    r"[a-z_][a-z0-9_]*/docs/(?:[\w-]+(?:\.[\w-]+)*/)*"
    r"(?:[\w-]+(?:\.[\w-]+)*\.md|llms\.txt)",
    flags=re.ASCII,
)
"""
Match package-relative Markdown and ``llms.txt`` paths under ``MODULE/docs/``.
"""

_MAX_LINES = 80
"""
Keep explicit line selections short while preserving full document reads.
"""

_MAX_TERM = 96
"""
Limit literal queries to short phrases or identifiers.
"""


def _document(
    root: Traversable,
    name: str,
    parser: argparse.ArgumentParser,
) -> Traversable:
    """
    Resolve a guide or a component manual without following redirects.

    Parameters
    ----------
    root : ``Traversable``
        Installed package or guidelines directory.
    name : str
        Guide filename or package-relative document path.
    parser : ``argparse.ArgumentParser``
        Command parser for usage errors.

    Returns
    -------
    ``Traversable``
        Validated document resource.
    """
    if "/" not in name:
        guides = {
            item.name: item
            for item in root.iterdir()
            if item.name.endswith(".md") and safe_resource(item) and item.is_file()
        }
        if name not in guides:
            available = ", ".join(sorted(guides)) or "(none)"
            parser.error(
                f"Orionis {VERSION} has no guide {name!r} in {root}. "
                f"Available guides: {available}.",
            )
        return guides[name]
    if not _DOC_PATH.fullmatch(name):
        parser.error(f"Invalid documentation path {name!r}. Use MODULE/docs/PATH.")
    resource = root
    for part in name.split("/"):
        resource = resource.joinpath(part)
        if not safe_resource(resource):
            parser.error(f"Invalid documentation path {name!r}.")
    if not resource.is_file():
        parser.error(f"Orionis {VERSION} has no document {name!r} in {root}.")
    return resource


def _excerpt(content: str, span: str, parser: argparse.ArgumentParser) -> str:
    """
    Read an inclusive one-based line range with the original line numbers.

    Parameters
    ----------
    content : str
        Decoded guide or manual.
    span : str
        Requested range in ``FIRST:LAST`` format.
    parser : ``argparse.ArgumentParser``
        Command parser for usage errors.

    Returns
    -------
    str
        Numbered lines up to the end of the document.
    """
    if not re.fullmatch(r"[1-9]\d{0,7}:[1-9]\d{0,7}", span, flags=re.ASCII):
        parser.error("Use --lines FIRST:LAST with positive line numbers.")
    start, end = map(int, span.split(":"))
    lines = content.splitlines()
    if start > len(lines) or not 0 <= end - start < _MAX_LINES:
        parser.error(
            f"Select 1 to {_MAX_LINES} consecutive lines. Document has {len(lines)}.",
        )
    return "".join(
        f"{number} {line}\n"
        for number, line in enumerate(lines[start - 1 : end], start)
    )


def _validate_operation(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser,
) -> None:
    """
    Restrict operation lookup to exact public names and a language.

    Parameters
    ----------
    args : ``argparse.Namespace``
        Parsed options with operation mode selected.
    parser : ``argparse.ArgumentParser``
        Command parser for usage errors.

    Returns
    -------
    None
        Reject unsupported arguments before reading the package.
    """
    if any(value is not None for value in (args.document, args.lines, args.module)):
        parser.error("Use --operation separately from DOCUMENT, --lines or --module.")
    if len(args.operation) > _MAX_TERM or not re.fullmatch(
        r"[A-Za-z]\w*(?:\.[A-Za-z]\w*)+",
        args.operation,
        flags=re.ASCII,
    ):
        parser.error("Use a public operation such as Queue.dispatch.")


def _validate_options(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser,
) -> None:
    """
    Validate the selected mode before accessing package resources.

    Parameters
    ----------
    args : ``argparse.Namespace``
        Parsed command options.
    parser : ``argparse.ArgumentParser``
        Command parser for usage errors.

    Returns
    -------
    None
        Reject conflicting options and normalize the literal search term.
    """
    if args.operation is not None:
        _validate_operation(args, parser)
        return
    if args.find is None:
        if args.module is not None or args.lang is not None:
            parser.error("--module and --lang require --find.")
        return
    if args.document is not None or args.lines is not None:
        parser.error("Use --find separately from DOCUMENT or --lines.")
    args.find = args.find.strip()
    if not args.find or not args.find.isprintable() or len(args.find) > _MAX_TERM:
        parser.error(f"Search for 1 to {_MAX_TERM} printable characters.")
    if args.module is not None and not re.fullmatch(r"[a-z][a-z0-9_]*", args.module):
        parser.error("Use a component name such as http or queues.")


def main() -> None:
    """
    Write the installed release, resource origin and selected context to stdout.

    Returns
    -------
    None
        Write UTF-8 text without loading the application.

    Raises
    ------
    SystemExit
        If the selection is invalid or the resource cannot be read.
    """
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "document",
        nargs="?",
        metavar="DOCUMENT",
        help="guide filename or MODULE/docs/PATH (default: INDEX.md)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--operation",
        metavar="CLASS.METHOD",
        help="show exact public declarations, overloads and available usage notes",
    )
    mode.add_argument(
        "--find",
        metavar="TERM",
        help="find text in up to five manual sections",
    )
    parser.add_argument(
        "--module",
        help="also search this component's Python files (e.g. --find Route.get "
        "--module support for a facade signature)",
    )
    parser.add_argument(
        "--lang",
        choices=("en", "es"),
        help="search language (default: en)",
    )
    parser.add_argument(
        "--lines",
        metavar="FIRST:LAST",
        help=f"read up to {_MAX_LINES} numbered lines from DOCUMENT, inclusive",
    )
    args = parser.parse_args()
    _validate_options(args, parser)
    search = args.find is not None or args.operation is not None
    name = args.document or ("manuals" if search else "INDEX.md")
    root = files("orionis" if search or "/" in name else "orionis.guidelines")
    try:
        if args.operation is not None:
            resource = root
            content = operation(root, args.operation, args.lang or "en") + "\n"
        elif search:
            resource = root
            content = find(root, args.find, args.module, args.lang or "en") + "\n"
        else:
            resource = _document(root, name, parser)
            content = resource.read_text(encoding="utf-8")
            if args.lines is not None:
                content = _excerpt(content, args.lines, parser)
    except (OSError, UnicodeError) as error:
        parser.error(f"Cannot read {name!r} from Orionis {VERSION} at {root}: {error}")
    sys.stdout.buffer.write(f"Orionis {VERSION} | {resource}\n\n{content}".encode())


if __name__ == "__main__":
    main()
