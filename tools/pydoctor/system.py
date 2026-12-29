# ruff: noqa: N815, SLF001
# Keep established public and external protocol names and signatures.
"""
Build the Orionis API reference with pydoctor.

Normalize type declarations, check documentation coverage and keep links
portable across filesystems.
"""

from __future__ import annotations
import ast
from collections import defaultdict
from functools import cache
from typing import TYPE_CHECKING
from urllib.parse import quote
from docutils import nodes  # pyright: ignore[reportMissingModuleSource]
from pydoctor import astbuilder, astutils, epydoc2stan, model

if TYPE_CHECKING:
    from pydoctor.epydoc.markup import ParsedDocstring  # pyright: ignore[reportMissingImports]
    from pydoctor.options import Options  # pyright: ignore[reportMissingImports]


class _PortableUrls:
    """
    Resolve links to pages renamed for case-insensitive filesystems.

    Members share the URL of their containing page and use an encoded anchor.
    """

    @property
    def url(self) -> str:
        """
        Return the relative URL for this object.

        Returns
        -------
        str
            Assigned page URL with an optional member anchor, or pydoctor's
            default URL when the page name is unchanged.
        """
        page = self.page_object
        page_url = self.system.pageUrls.get(page.fullName())
        if page_url is None:
            return super().url
        if page is self:
            return page_url
        return f"{page_url}#{quote(self.name)}"


def _stabilize_toc(parsed: ParsedDocstring, depth: int) -> None:
    """
    Cache sidebar navigation and remove backlinks to temporary entries.

    Parameters
    ----------
    parsed : ``pydoctor.epydoc.markup.ParsedDocstring``
        Docstring shared by the page and its sidebars.
    depth : int
        Heading depth to cache immediately.

    Returns
    -------
    None
        Replace the docstring's table-of-contents builder in place.
    """
    original = parsed.get_toc

    @cache
    def get_toc(depth: int) -> ParsedDocstring | None:
        """
        Build a reusable table of contents for the requested depth.

        Parameters
        ----------
        depth : int
            Maximum number of heading levels to include.

        Returns
        -------
        ``pydoctor.epydoc.markup.ParsedDocstring`` or None
            Links to section headings, or None when no contents are available.
        """
        toc = original(depth)
        if toc is not None:
            for title in parsed.to_node().findall(nodes.title):
                title.attributes.pop("refid", None)
            for reference in toc.to_node().findall(nodes.reference):
                reference["ids"] = []
        return toc

    parsed.get_toc = get_toc
    get_toc(depth)


def _copy_syntax[T](value: T) -> T:
    """
    Copy syntax fields without following parent references.

    Parameters
    ----------
    value : ``T``
        Syntax node, field list or scalar from the source tree.

    Returns
    -------
    ``T``
        Copy of the node or list with source locations preserved, or the
        original scalar.
    """
    if isinstance(value, ast.AST):
        copied = type(value)(
            **{name: _copy_syntax(field) for name, field in ast.iter_fields(value)},
        )
        return ast.copy_location(copied, value)
    if isinstance(value, list):
        return [_copy_syntax(item) for item in value]
    return value


class _TypeAliasNormalizer(ast.NodeTransformer):
    """
    Translate PEP 695 aliases into annotated assignments for pydoctor.

    Each assignment retains the alias name, value and source location.
    """

    def visitTypeAlias(self, node: ast.TypeAlias) -> ast.AnnAssign:
        """
        Mark an alias with the ``typing.TypeAlias`` annotation.

        Parameters
        ----------
        node : ast.TypeAlias
            Alias declaration in the documentation tree.

        Returns
        -------
        ast.AnnAssign
            Assignment that pydoctor can index as a type alias.
        """
        return ast.copy_location(
            ast.AnnAssign(
                target=node.name,
                annotation=ast.Attribute(
                    value=ast.Name(id="typing", ctx=ast.Load()),
                    attr="TypeAlias",
                    ctx=ast.Load(),
                ),
                value=node.value,
                simple=1,
            ),
            node,
        )

    visit_TypeAlias = visitTypeAlias  # ast.NodeVisitor protocol


class _AnnotationParser(astutils._AnnotationStringParser):
    """
    Resolve forward references while preserving schema metadata.

    Handle ``Field`` and ``Choice`` like ``Annotated`` and ``Literal``, respectively.
    """

    def visitSubscript(self, node: ast.Subscript) -> ast.Subscript:
        """
        Parse strings in type positions of a subscripted annotation.

        Parameters
        ----------
        node : ast.Subscript
            Annotation that may include literal values or field metadata.

        Returns
        -------
        ast.Subscript
            Annotation with literal choices and metadata left intact.

        Raises
        ------
        SyntaxError
            If a quoted type cannot be parsed as a single expression.
        """
        name = ast.unparse(node.value).rsplit(".", 1)[-1]
        if name in {"Literal", "Choice"}:
            return node
        if name in {"Annotated", "Field"} and isinstance(node.slice, ast.Tuple):
            annotation = _copy_syntax(node)
            annotation.slice.elts[0] = self.visit(annotation.slice.elts[0])
            return annotation
        return super().visit_Subscript(node)

    visit_Subscript = visitSubscript  # ast.NodeVisitor protocol


class _ModuleVisitor(astbuilder.ModuleVistor):
    """
    Collect documentation for annotated attributes and explicit type aliases.

    Keep an alias in the model even when it refers to a single imported name.
    """

    def visitAnnAssign(self, node: ast.AnnAssign) -> None:
        """
        Parse an annotated assignment and attach its documentation.

        Report invalid type expressions and fall back to the original annotation.

        Parameters
        ----------
        node : ast.AnnAssign
            Attribute or type-alias declaration being documented.

        Returns
        -------
        None
            Update the current model object unless pydoctor skips the assignment.
        """
        current = self.builder.current
        try:
            annotation = _AnnotationParser().visit(_copy_syntax(node.annotation))
        except SyntaxError as error:
            current.module.report(
                f"syntax error in annotation: {error}",
                lineno_offset=node.annotation.lineno,
                section="annotation",
            )
            annotation = node.annotation
        annotation = astutils.upgrade_annotation(annotation, current)
        try:
            if isinstance(node.target, ast.Name) and astutils.is_using_annotations(
                annotation,
                ("typing.TypeAlias", "typing_extensions.TypeAlias"),
                current,
            ):
                # Explicit aliases must remain documented objects even when their
                # value is a single imported name, such as HttpResponse = Response.
                if isinstance(current, model.Module):
                    self._handleModuleVar(
                        node.target.id,
                        annotation,
                        node.value,
                        node.lineno,
                        augassign=None,
                    )
                elif isinstance(current, model.Class):
                    self._handleClassVar(
                        node.target.id,
                        annotation,
                        node.value,
                        node.lineno,
                        augassign=None,
                    )
            else:
                self._handleAssignment(node.target, annotation, node.value, node.lineno)
        except astbuilder.IgnoreAssignment:
            return
        self._handleAssignmentDoc(node, node.target)

    visit_AnnAssign = visitAnnAssign  # ast.NodeVisitor protocol


class _ASTBuilder(astbuilder.ASTBuilder):
    """
    Prepare a copy of each module's syntax tree for pydoctor.

    Use the Orionis visitor to process annotated assignments.
    """

    ModuleVistor = _ModuleVisitor

    def processModuleAST(self, mod_ast: ast.Module, mod: model.Module) -> None:
        """
        Normalize aliases and restore parent links before visiting the module.

        Parameters
        ----------
        mod_ast : ast.Module
            Parsed source module.
        mod : ``pydoctor.model.Module``
            Documentation object receiving the parsed definitions.

        Returns
        -------
        None
            Populate the module's documentation model.
        """
        normalized = _TypeAliasNormalizer().visit(_copy_syntax(mod_ast))
        ast.fix_missing_locations(normalized)
        astutils.Parentage().visit(normalized)
        super().processModuleAST(normalized, mod)


class DocumentationSystem(model.System):
    """
    Build and validate the Orionis documentation model.

    Attributes
    ----------
    pageUrls : dict[str, str]
        Replacement page URLs keyed by fully qualified object name.
    """

    defaultBuilder = _ASTBuilder  # pydoctor System protocol

    def __init__(self, options: Options | None = None) -> None:
        """
        Initialize the model and register portable URL handling.

        Parameters
        ----------
        options : ``pydoctor.options.Options`` or None, optional
            Generator settings. Use pydoctor defaults when omitted.

        Returns
        -------
        None
            Prepare the URL mapping before processing modules.
        """
        super().__init__(options)
        self.pageUrls: dict[str, str] = {}
        for kind in ("Class", "Function", "Module", "Package", "Attribute"):
            self._factory.add_mixin(kind, _PortableUrls)

    def _assignPageUrls(self) -> None:
        """
        Assign unique filenames to pages whose URLs differ only in case.

        Returns
        -------
        None
            Record replacement URLs in ``pageUrls``, giving classes priority
            over modules when their names collide.
        """
        groups = defaultdict(list)
        for obj in self.allobjects.values():
            if obj.documentation_location is model.DocLocation.OWN_PAGE:
                groups[obj.url.casefold()].append(obj)
        used = set(groups)
        for group in groups.values():
            ordered = sorted(
                group,
                key=lambda obj: (
                    isinstance(obj, model.Module),
                    obj.fullName(),
                ),
            )
            for obj in ordered[1:]:
                stem = obj.url.removesuffix(".html")
                kind = obj.kind.name.lower()
                candidate = f"{stem}.{kind}.html"
                counter = 2
                while candidate.casefold() in used:
                    candidate = f"{stem}.{kind}-{counter}.html"
                    counter += 1
                used.add(candidate.casefold())
                self.pageUrls[obj.fullName()] = candidate

    def postProcess(self) -> None:  # NOSONAR
        """
        Finalize page links and check documentation coverage.

        Count NumPy attribute descriptions, stabilize sidebar links and check
        annotated functions for return or yield descriptions.

        Returns
        -------
        None
            Update the model and report missing descriptions through pydoctor.
        """
        super().postProcess()
        self._assignPageUrls()
        for obj in self.allobjects.values():
            epydoc2stan.ensure_parsed_docstring(obj)
            if obj.docstring is None and obj.parsed_docstring is not None:
                obj.docstring = obj.parsed_docstring.to_text()
            if obj.isVisible and not any(
                source.docstring and source.docstring.strip()
                for source in obj.docsources()
            ):
                obj.report("Missing API documentation.", section="documentation")
            if obj.parsed_docstring is not None:
                _stabilize_toc(obj.parsed_docstring, self.options.sidebartocdepth)
                if isinstance(obj, model.Function) and "return" in obj.annotations:
                    descriptions = (
                        field.body().to_text().strip()
                        for field in obj.parsed_docstring.fields
                        if field.tag() in {"return", "returns", "yield", "yields"}
                    )
                    if not any(descriptions):
                        obj.report(
                            "Missing return or yield description.",
                            section="documentation",
                        )
                    tags = {field.tag() for field in obj.parsed_docstring.fields}
                    if tags & {"yield", "yields"} and not tags & {
                        "return",
                        "returns",
                        "rtype",
                        "returntype",
                    }:
                        # NumPy generators document their output with Yields.
                        # Keep the iterator annotation in obj.signature while
                        # avoiding an additional, empty inferred Returns table.
                        obj.annotations = {
                            name: annotation
                            for name, annotation in obj.annotations.items()
                            if name != "return"
                        }
