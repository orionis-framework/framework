"""
Extract public signatures from package sources without importing services.

Keep this module independent of Orionis imports for isolated distribution builds.
"""

from __future__ import annotations

import ast
import json
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable

FORMAT = 1
"""
Identify the on-disk signature format independently of the package version.
"""

FACADE = "orionis.support.facades"
"""
Identify the supported public import path for facade classes.
"""

type Signatures = dict[str, list[str]]
"""
Group signatures with their source line by method, preserving overload order.
"""


def source(root: Traversable, path: str) -> str:
    """
    Read a package source with canonical newlines and no filesystem redirects.

    Parameters
    ----------
    root : ``Traversable``
        Orionis package resource.
    path : str
        Internal resource name relative to the package.

    Returns
    -------
    str
        UTF-8 source text with normalized line endings.
    """
    item = root
    for part in path.split("/"):
        if not part or part in {".", ".."} or "\\" in part or ":" in part:
            msg = "Invalid package resource."
            raise ValueError(msg)
        item = item.joinpath(part)
        if isinstance(item, Path) and (item.is_symlink() or item.is_junction()):
            msg = "Refusing a redirected operation resource."
            raise ValueError(msg)
    return item.read_text(encoding="utf-8").replace("\r\n", "\n")


def exports(root: Traversable) -> dict[str, str]:
    """
    Locate typed facades through the package's explicit lazy exports.

    Parameters
    ----------
    root : ``Traversable``
        Package root containing the facade namespace.

    Returns
    -------
    dict of str
        Public class names mapped to package-relative stub paths.
    """
    tree = ast.parse(source(root, "support/facades/__init__.py"))
    result = {}
    for node in tree.body:
        if (
            not isinstance(node, ast.Assign)
            or ast.unparse(node.targets[0]) != "_EXPORTS"
        ):
            continue
        for name, (module, owner) in ast.literal_eval(node.value).items():
            namespace, _, stem = module.rpartition(".")
            if namespace == FACADE and name == owner and stem.isidentifier():
                path = f"support/facades/{stem}.pyi"
                if root.joinpath(*path.split("/")).is_file():
                    result[name] = path
    return result


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """
    Render a bound method with generic, positional and keyword constraints.

    Parameters
    ----------
    node : ast.FunctionDef or ast.AsyncFunctionDef
        Fresh method node owned by the extractor.

    Returns
    -------
    str
        Signature and declaration line without the implicit receiver.
    """
    args = node.args
    positional = args.posonlyargs or args.args
    if positional and positional[0].arg in {"cls", "self"}:
        positional.pop(0)
    prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
    params = ", ".join(map(ast.unparse, node.type_params))
    generics = f"[{params}]" if params else ""
    result = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"{node.lineno} {prefix}{node.name}{generics}({ast.unparse(args)}){result}"


def declarations(text: str, owner: str) -> Signatures:
    """
    Extract public methods defined on a single class.

    Parameters
    ----------
    text : str
        Python source or type stub.
    owner : str
        Class name declared at module level.

    Returns
    -------
    Signatures
        Methods excluding private members and the facade resolution protocol.
    """
    result: Signatures = {}
    for cls in ast.parse(text).body:
        if not isinstance(cls, ast.ClassDef) or cls.name != owner:
            continue
        for node in cls.body:
            if (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and not node.name.startswith("_")
                and node.name not in {"resolve", "getFacadeAccessor"}
            ):
                result.setdefault(node.name, []).append(_signature(node))
    return result


def revision(text: str) -> str:
    """
    Identify the exact declaration source independent of checkout location.

    Parameters
    ----------
    text : str
        Normalized source text.

    Returns
    -------
    str
        Full source digest used to reject stale entries.
    """
    return sha256(text.encode()).hexdigest()


def build_catalog(package: Path, version: str) -> list[Path]:
    """
    Generate deterministic per-facade resources in a distribution staging tree.

    Parameters
    ----------
    package : pathlib.Path
        Staged package including the public stubs.
    version : str
        Distribution version selected by the build.

    Returns
    -------
    list of pathlib.Path
        Generated resources to include in the distribution.
    """
    output = package / "guidelines" / "operations"
    output.mkdir(parents=True, exist_ok=True)
    generated = []
    for owner, path in sorted(exports(package).items()):
        text = source(package, path)
        record = {
            "format": FORMAT,
            "version": version,
            "owner": owner,
            "source": path,
            "revision": revision(text),
            "methods": declarations(text, owner),
        }
        destination = output / f"{owner}.json"
        destination.write_text(
            json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        generated.append(destination)
    return generated
