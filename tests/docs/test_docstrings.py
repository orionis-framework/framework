"""Check NumPy docstrings in public Python sources and type stubs."""

import ast
import re
import unittest
from pathlib import Path

_SECTION = re.compile(r"^([A-Za-z ]+)\n-+\n", re.MULTILINE)
_EXAMPLES = re.compile(r"^\s*examples?\s*:?\s*$", re.IGNORECASE | re.MULTILINE)


def _parameters(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    """List parameter names in declaration order, including variadic arguments.

    Parameters
    ----------
    node : ast.FunctionDef or ast.AsyncFunctionDef
        Function or method declaration to inspect.

    Returns
    -------
    list[str]
        Names as written in the signature, without variadic prefixes.
    """
    args = node.args
    return [
        arg.arg
        for arg in (
            *args.posonlyargs,
            *args.args,
            args.vararg,
            *args.kwonlyargs,
            args.kwarg,
        )
        if arg is not None
    ]


def _check_sections(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    doc: str,
) -> str | None:
    """Check the signature and descriptions that Ruff cannot infer.

    Parameters
    ----------
    node : ast.FunctionDef or ast.AsyncFunctionDef
        Declaration that owns the documentation.
    doc : str
        Docstring with indentation removed by the AST parser.

    Returns
    -------
    str or None
        First problem found, or None for complete sections.
    """
    blocks = _SECTION.split(doc)
    sections = dict(zip(blocks[1::2], blocks[2::2], strict=True))
    if not ({"Returns", "Yields"} & sections.keys()):
        return "missing Returns or Yields"
    documented = []
    for name in ("Parameters", "Returns", "Yields", "Raises"):
        if name not in sections:
            continue
        for entry in re.split(r"\n(?=\S)", sections[name].strip()):
            header, _, description = entry.partition("\n")
            if not description.startswith("    ") or not description.strip():
                return f"missing description in {name} for {header}"
            if name == "Parameters":
                names, _, annotation = header.partition(" : ")
                if not annotation.strip():
                    return f"missing parameter type for {names}"
                # Pydoctor needs literal markup around names ending in "_".
                documented.extend(item.strip(" *`") for item in names.split(","))
    expected = _parameters(node)
    # Pydoctor lists cls on implicit class hooks without a classmethod decorator.
    shows_cls = node.name in {"__new__", "__init_subclass__"} and not any(
        isinstance(item, ast.Name) and item.id == "classmethod"
        for item in node.decorator_list
    )
    if (
        expected
        and expected[0] in {"self", "cls"}
        and expected[0] not in documented
        and not shows_cls
    ):
        expected.pop(0)
    if documented != expected:
        return f"expected parameters {expected}, found {documented}"
    return None


def _inspect_source(path: Path, *, separate_summary: bool = False) -> list[str]:
    """
    Find missing documentation or incomplete sections in one Python file.

    Parameters
    ----------
    path : Path
        Source file or typing stub.
    separate_summary : bool, optional
        Require the summary to start on the line after the opening quotes.

    Returns
    -------
    list[str]
        Diagnostics with source locations for all affected definitions.
    """
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    problems = []
    for node in ast.walk(ast.parse(text, filename=str(path))):
        if not isinstance(
            node,
            (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
        ):
            continue
        # D418 reserves runtime documentation for the concrete implementation.
        if path.suffix == ".py" and any(
            ast.unparse(item).split(".")[-1] == "overload"
            for item in getattr(node, "decorator_list", ())
        ):
            continue
        doc = ast.get_docstring(node)
        opening = lines[node.body[0].lineno - 1].lstrip() if doc else ""
        message = None
        if not doc:
            message = "missing docstring"
        elif not re.match(r'^[rR]?"""', opening):
            message = "use triple double quotes"
        elif separate_summary and not re.fullmatch(r'[rR]?"""', opening):
            message = "start the summary on the line after the opening quotes"
        elif _EXAMPLES.search(doc):
            message = "remove the Examples section"
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            message = _check_sections(node, doc)
        if message:
            problems.append(f"{path}:{getattr(node, 'lineno', 1)}: {message}")
    return problems


class TestDocstrings(unittest.TestCase):
    """
    Check NumPy docstrings across the repository.

    Include the framework, public tests, benchmarks and maintenance tools.
    """

    def testPublicDocstrings(self) -> None:
        """
        Check nested definitions and stubs in addition to the public API.

        Returns
        -------
        None
            Report all incomplete definitions in one test failure.
        """
        root = Path(__file__).resolve().parents[2]
        issues = []
        for tree in ("orionis", "tests", "benchmarks", "tools"):
            for directory, folders, names in (root / tree).walk(on_error=self.fail):
                if directory == root / "tests" and "real_database" in folders:
                    folders.remove("real_database")
                for name in names:
                    if name.endswith((".py", ".pyi")):
                        issues.extend(
                            _inspect_source(
                                directory / name,
                                separate_summary=tree == "tools",
                            ),
                        )
        if issues:
            self.fail("\n".join(sorted(issues)))
