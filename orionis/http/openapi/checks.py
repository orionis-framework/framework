"""Batch reachable schemas and validate linked request and response examples."""

from __future__ import annotations
from typing import TYPE_CHECKING
from orionis.http.payload.uploaded_file import UploadedFile
from orionis.schemas.json_schema import (
    SchemaMetadataError,
    schema_components,
    validate_example,
    walk_annotations,
)

if TYPE_CHECKING:
    from orionis.http.openapi.diagnostics import Diagnostics
    from orionis.http.routes.entities.compiled_route import CompiledRoute


class Schemas:
    """Collect input and output roots and validate examples after linking."""

    def __init__(self, diagnostics: Diagnostics) -> None:
        """
        Allocate a build-local registry.

        Parameters
        ----------
        diagnostics : Diagnostics
            Collector for findings about the generated contract.

        Returns
        -------
        None
            Start without any application types.
        """
        self._roots: dict[
            tuple[int, bool, bool],
            tuple[object, dict, CompiledRoute],
        ] = {}
        """Strong references prevent identity reuse during this build."""
        self._samples: list[tuple[object, dict, CompiledRoute]] = []
        """Named examples and their deferred schema roots."""
        self._diagnostics = diagnostics
        """Private findings."""

    def root(
        self,
        model: object,
        route: CompiledRoute,
        *,
        output: bool = False,
        multipart: bool = False,
    ) -> dict:
        """
        Reserve a schema to be populated by the document-wide batch.

        Parameters
        ----------
        model : object
            Python type to describe in the schema.
        route : CompiledRoute
            Compiled route whose contract is being inspected.
        output : bool, optional
            Whether the schema represents a serialized response.
        multipart : bool, optional
            Whether to describe fields from a multipart request.

        Returns
        -------
        dict
            Shared root for this type and direction.
        """
        key = id(model), output, multipart
        return self._roots.setdefault(key, (model, {}, route))[1]

    def media(
        self,
        spec: dict,
        route: CompiledRoute,
        *,
        output: bool = False,
        multipart: bool = False,
    ) -> dict:
        """
        Transform a media declaration, preserving an explicitly opaque MIME type.

        Parameters
        ----------
        spec : dict
            Declared media type options and schema.
        route : CompiledRoute
            Compiled route whose contract is being inspected.
        output : bool, optional
            Whether the schema represents a serialized response.
        multipart : bool, optional
            Whether to describe fields from a multipart request.

        Returns
        -------
        dict
            Media type with optional examples and a deferred root.
        """
        content = {}
        if spec.get("schema") is not None:
            content["schema"] = self.root(
                spec["schema"],
                route,
                output=output,
                multipart=multipart,
            )
        if samples := spec.get("examples"):
            if "schema" not in content:
                self._diagnostics.add(route, "OAS007", "Examples require a schema.")
                return content
            content["examples"] = {
                name: {"value": val} for name, val in samples.items()
            }
            for value in samples.values():
                self._samples.append((value, content["schema"], route))
        return content

    def finalize(self) -> dict:
        """Link selected types without expanding recursive references inline.

        Returns
        -------
        dict
            Only the definitions reached by included operations.
        """
        sources = list(self._roots.values())
        outputs = frozenset(i for i, (_, output, _) in enumerate(self._roots) if output)
        models = [item[0] for item in sources]
        multipart = {i for i, (_, _, form) in enumerate(self._roots) if form}
        try:
            roots, components = schema_components(
                models,
                output_indices=outputs,
                binary_type=UploadedFile if multipart else None,
            )
            # The native schema hook is shared by every root in this batch.
            # Do not let an upload become a JSON parameter, body or result.
            if multipart:
                ordinary = (m for i, m in enumerate(models) if i not in multipart)
                if any(t is UploadedFile for t in walk_annotations(ordinary)):
                    message = "Uploads require multipart/form-data."
                    raise ValueError(message)
        except ValueError as exc:
            code = "OAS007" if isinstance(exc, SchemaMetadataError) else "OAS005"
            for _, _, route in sources:
                self._diagnostics.add(
                    route,
                    code,
                    "Incompatible schema batch or metadata.",
                )
            return {}
        for root, (_, target, _route) in zip(roots, sources, strict=True):
            target.update(root)
        for value, schema, route in self._samples:
            try:
                validate_example(value, schema, components)
            except ValueError:
                self._diagnostics.add(route, "OAS007", "Invalid media example.")
        return components


def validation_error() -> dict:
    """Describe native API validation failures using their public JSON shape.

    Returns
    -------
    dict
        OpenAPI component for a mapping of field names to rule violations.
    """
    return {
        "type": "object",
        "required": ["message", "errors"],
        "properties": {
            "message": {"type": "string"},
            "errors": {
                "type": "object",
                "additionalProperties": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["rule", "message"],
                        "properties": {
                            "rule": {"type": "string"},
                            "message": {"type": "string"},
                        },
                    },
                },
            },
        },
    }
