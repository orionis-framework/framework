"""
Locate relevant manual passages and source files without loading components.

Keep documentation examples separate from statically declared Python methods.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator
    from importlib.resources.abc import Traversable


_MAX_HITS = 5
"""
Limit the number of distinct manual sections in one response.
"""

_EXCERPT = 160
"""
Bound the length of a matching line, including long Markdown tables.
"""

_SIGNATURE = 384
"""
Limit each declaration to a single short line.
"""

HISTORICAL_DOCS = frozenset(
    {
        "foundation/docs/en/documentation-audit.md",
        "foundation/docs/es/documentation-audit.md",
        "http/docs/es/outbound-client/README.md",
    },
)
"""
Keep past audits and design proposals available only by explicit path.
"""


def safe_resource(item: Traversable) -> bool:
    """
    Skip filesystem redirects when walking bundled documentation.

    Parameters
    ----------
    item : ``Traversable``
        Resource inside the trusted Python package.

    Returns
    -------
    bool
        Whether the reader can descend into or open the resource.
    """
    return not isinstance(item, Path) or not (item.is_symlink() or item.is_junction())


def _walk(
    folder: Traversable,
    prefix: str,
    suffixes: tuple[str, ...],
) -> Iterator[tuple[str, Traversable]]:
    """
    Walk one resource tree without following links or private build folders.

    Parameters
    ----------
    folder : ``Traversable``
        Selected component or language directory.
    prefix : str
        Path relative to the Orionis package.
    suffixes : tuple of str
        File endings to include.

    Yields
    ------
    tuple of str and ``Traversable``
        Relative name and matching resource.
    """
    for item in folder.iterdir():
        if item.name.startswith(".") or item.name == "__pycache__":
            continue
        name = f"{prefix}/{item.name}"
        if not safe_resource(item):
            continue
        if item.name.endswith(suffixes) and item.is_file():
            yield name, item
        elif item.is_dir() and item.name != "docs":
            yield from _walk(item, name, suffixes)


def _snippet(line: str, offset: int, heading: str) -> tuple[int, str]:
    """
    Rank a matching line and retain a short excerpt around the search term.

    Parameters
    ----------
    line : str
        Original Markdown line.
    offset : int
        Start of the match.
    heading : str
        Closest section title.

    Returns
    -------
    tuple of int and str
        Sort priority and a contextual excerpt.
    """
    start = max(0, min(len(line) - _EXCERPT, offset - _EXCERPT // 3))
    snippet = line[start : start + _EXCERPT].strip()
    if start:
        snippet = "…" + snippet
    if start + _EXCERPT < len(line):
        snippet += "…"
    if line.startswith("#"):
        return 0, snippet
    title = f"{heading[:72]} | " if heading else ""
    # Prefer examples over navigation links.
    rank = 2 if "](" in line else 1
    return rank, title + snippet


def _passages(
    text: str,
    name: str,
    term: str,
) -> Iterator[tuple[int, str, int, str]]:
    """
    Select the first matching line of each Markdown section.

    Parameters
    ----------
    text : str
        Manual content for a single language.
    name : str
        Package-relative manual path.
    term : str
        Lowercase literal search term.

    Yields
    ------
    tuple
        Priority, path, line number and a short contextual excerpt.
    """
    heading = ""
    found = fenced = False
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if not fenced and line.startswith("#"):
            heading = line.lstrip("# ").strip()
            found = False
        if found or (offset := line.lower().find(term)) < 0:
            continue
        found = True
        rank, snippet = _snippet(line, offset, heading)
        yield rank, name, number, snippet


def _methods(text: str, owner: str, member: str) -> Iterator[tuple[int, str]]:
    """
    Read direct method declarations without importing or evaluating the source.

    Parameters
    ----------
    text : str
        Python source or typing stub.
    owner : str
        Exact top-level class name.
    member : str
        Exact method name.

    Yields
    ------
    tuple of int and str
        Declaration line and normalized signature, including decorators.
    """
    if owner not in text or member not in text:
        return
    try:
        tree = ast.parse(text)
    except SyntaxError:
        # An incomplete checkout can still provide literal matches.
        return
    methods = (
        method
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == owner
        for method in node.body
        if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
        and method.name == member
    )
    for method in methods:
        # Unparse the declaration only, retaining generics and keyword-only flags.
        method.body = [ast.Pass()]
        signature = " | ".join(ast.unparse(method).rsplit(":", 1)[0].splitlines())
        if len(signature) > _SIGNATURE:
            signature = signature[:_SIGNATURE] + "…"
        yield method.lineno, signature


def _locations(component: Traversable, term: str) -> list[str]:
    """
    Locate Python declarations and literal matches in one component.

    Parameters
    ----------
    component : ``Traversable``
        Package selected by the caller.
    term : str
        Case-sensitive spelling of a symbol, flag or other literal.

    Returns
    -------
    list of str
        Up to three direct method signatures or ranked literal matches.
    """
    definition = re.compile(
        r"^[ \t]*(?:async )?(?:class|def) +" + re.escape(term) + r"\b",
        re.MULTILINE,
    )
    qualified = re.fullmatch(r"([A-Z]\w*)\.([a-zA-Z_]\w*)", term, flags=re.ASCII)
    declarations = []
    hits = []
    for name, item in _walk(component, component.name, (".py", ".pyi")):
        content = item.read_text(encoding="utf-8")
        if qualified:
            owner, member = qualified.groups()
            declarations.extend(
                (name, number, signature)
                for number, signature in _methods(content, owner, member)
            )
        index = content.find(term)
        if index < 0:
            continue
        match = definition.search(content)
        offset = match.start() if match else index
        hits.append((match is None, name, content.count("\n", 0, offset) + 1))
    if declarations:
        return [
            f"{name}:{number} | {term} | {signature}"
            for name, number, signature in sorted(declarations)[:3]
        ]
    return [f"{name}:{number}" for _, name, number in sorted(hits)[:3]]


def _manual_matches(
    folder: Traversable,
    prefix: str,
    needle: str,
) -> Iterator[tuple[int, str, int, str]]:
    """
    Search the current manuals for a single component and language.

    Parameters
    ----------
    folder : ``Traversable``
        Selected language directory.
    prefix : str
        Package-relative path to that directory.
    needle : str
        Lowercase literal search term.

    Yields
    ------
    tuple
        Ranked manual passages with their source locations.
    """
    if not safe_resource(folder) or not folder.is_dir():
        return
    for name, item in _walk(folder, prefix, (".md",)):
        if name in HISTORICAL_DOCS:
            continue
        text = item.read_text(encoding="utf-8")
        if needle in text.lower():
            yield from _passages(text, name, needle)


def find(
    root: Traversable,
    term: str,
    module: str | None,
    language: str,
) -> str:
    """
    Search local manuals and optionally return matching source locations.

    Parameters
    ----------
    root : ``Traversable``
        Resource root of the selected Orionis package.
    term : str
        Nonempty literal phrase, flag or identifier.
    module : str or None
        Component name or None to search manuals across components.
    language : str
        Manual language directory.

    Returns
    -------
    str
        Bounded matches with package-relative paths and one-based line numbers.
    """
    results = []
    locations = []
    found_component = False
    needle = term.lower()
    components = (
        item
        for item in root.iterdir()
        if (module is None or item.name == module)
        and item.name.isidentifier()
        and safe_resource(item)
    )
    for component in components:
        docs = component.joinpath("docs")
        if not safe_resource(docs) or not docs.is_dir():
            continue
        found_component = True
        folder = docs.joinpath(language)
        if module:
            locations = _locations(component, term)
        prefix = f"{component.name}/docs/{language}"
        results.extend(_manual_matches(folder, prefix, needle))
    if module and not found_component:
        return "No matches. Check the component name in INDEX.md."
    lines = [
        f"{name}:{number} | {snippet}"
        for _, name, number, snippet in sorted(results)[:_MAX_HITS]
    ]
    if locations:
        lines.append("Source | " + " | ".join(locations))
    return "\n".join(lines) or (
        "No matches. Check spelling, try a shorter term or switch language. "
        "For facade methods use --module support."
    )
