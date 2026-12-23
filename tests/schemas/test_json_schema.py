# ruff: noqa: PT009, PT027, TC001
# Use Orionis assertions and preserve metadata needed by runtime annotations.
"""Exercise the transport-independent native JSON Schema adapter."""

from collections.abc import MutableMapping
from enum import Enum
import json
from typing import Annotated, Literal, NotRequired, TypedDict
from unittest.mock import patch
from uuid import UUID
import msgspec
from orionis.schemas import Schema
from orionis.schemas.constraints import MinLength
from orionis.schemas.fields import Field
from orionis.schemas.json_schema import (
    SchemaMetadataError,
    schema_components,
    validate_example,
)
from orionis.schemas.metadata import (
    Coerce,
    Description,
    Examples,
    ExtraJsonSchema,
    Title,
)
from orionis.schemas.rule import Rule
from orionis.test import TestCase


class PreviewIn(Schema, rename="camel", forbid_unknown_fields=True):
    """Keep private-model-notes out of the published model."""

    display_name: Field[
        str,
        MinLength(3),
        Description("Public name"),
        Examples(["Ana"]),
    ]
    note: str | None
    active: bool = True


class _Color(Enum):
    """Keep private-enum-notes out of the published enum."""

    BLUE = "blue"
    RED = "red"


class _Tree(msgspec.Struct, omit_defaults=True):
    """Represent recursive children without duplicating their schema."""

    color: _Color
    children: list[_Tree] = msgspec.field(default_factory=list)


class _Output(TypedDict):
    """Use keyword names as business fields."""

    default: _Tree
    description: NotRequired[dict[str, list[PreviewIn]]]


class _First(msgspec.Struct, tag=1):
    """Use a numeric discriminator."""

    left: int


class _Second(msgspec.Struct, tag=2):
    """Use a different numeric discriminator."""

    right: str


type _MaybeId = int | msgspec.UnsetType
"""An explicitly provided identifier or native omission sentinel."""


class _Entry(msgspec.Struct, rename="camel", tag=3):
    """Allow an explicitly supplied field to disappear on encoding."""

    public_id: _MaybeId
    note: str | None = None
    skipped: str | msgspec.UnsetType = msgspec.UNSET


class _EntryOutput(msgspec.Struct):
    """Reserve the natural name of another model's output."""

    count: int


class _Page(msgspec.Struct, omit_defaults=True):
    """Propagate changed leaf shapes through an unchanged recursive parent."""

    item: _Entry | _First
    children: list[_Page] = msgspec.field(default_factory=list)


class _Row(msgspec.Struct, array_like=True, omit_defaults=True):
    """Encode all positions, even when the default could be omitted on input."""

    count: int = 0


class _Compact(msgspec.Struct, omit_defaults=True):
    """Omit literal defaults and native empty collections when encoding."""

    value: str = "private-text"
    items: list[int] = msgspec.field(default_factory=list)
    integer: int = msgspec.field(default_factory=int)


class _FakeRestriction(TypedDict):
    """Inject an unenforced constraint behind a typed mapping."""

    field: list[Annotated[str, msgspec.Meta(extra_json_schema={"const": "bad"})]]


type _Generic[T] = list[Annotated[T, msgspec.Meta(extra_json_schema={"const": 1})]]


def _private_default() -> str:
    """Reject application default evaluation during export.

    Returns
    -------
    str
        No default is evaluated.

    Raises
    ------
    AssertionError
        Always when called.
    """
    message = "Do not run factories to generate schemas."
    raise AssertionError(message)


class _NoEffects(Schema):
    """Detect calls into constructors and native factories."""

    quantity: Field[
        int,
        Coerce(),
        Rule(),
        Title("Units"),
        ExtraJsonSchema({"readOnly": True, "$comment": "private-comment"}),
    ]
    deferred: str = msgspec.field(default_factory=_private_default)
    optional: str = "private-default"

    def __post_init__(self) -> None:
        """Reject unwanted construction by documentation tools.

        Returns
        -------
        None
            No instances should be built.

        Raises
        ------
        AssertionError
            Whenever a constructor runs.
        """
        message = "Do not construct application data to validate examples."
        raise AssertionError(message)


class TestJsonSchema(TestCase):
    """Check schema composition against native wire behavior."""

    def testCanonicalInput(self) -> None:
        """Distinguish required nullable fields from omittable fields.

        Returns
        -------
        None
            Check aliases, field metadata, constraints and example validation.
        """
        (root,), components = schema_components([PreviewIn])
        self.assertEqual(root, {"$ref": "#/components/schemas/PreviewIn"})
        self.assertEqual(
            components["PreviewIn"],
            {
                "title": "PreviewIn",
                "type": "object",
                "properties": {
                    "displayName": {
                        "type": "string",
                        "description": "Public name",
                        "examples": ["Ana"],
                        "minLength": 3,
                    },
                    "note": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                    "active": {"type": "boolean"},
                },
                "required": ["displayName", "note"],
                "additionalProperties": False,
            },
        )
        valid = {"displayName": "Ana", "note": None}
        validate_example(valid, root, components)
        for invalid in (
            {"displayName": "Ana"},
            {"display_name": "Ana", "note": None},
            {**valid, "displayName": "A"},
            {**valid, "admin": True},
            {**valid, "active": 1},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(SchemaMetadataError):
                validate_example(invalid, root, components)

    def testDefaultPresenceByDirection(self) -> None:
        """Check ordinary default values against the actual encoded object.

        Returns
        -------
        None
            Require defaulted keys only when the encoder always emits them.
        """
        (source, target), components = schema_components(
            [PreviewIn, PreviewIn],
            output_indices=frozenset({1}),
        )
        self.assertEqual(source, {"$ref": "#/components/schemas/PreviewIn"})
        self.assertEqual(target, {"$ref": "#/components/schemas/PreviewInOutput"})
        self.assertEqual(components["PreviewIn"]["required"], ["displayName", "note"])
        self.assertEqual(
            components["PreviewInOutput"]["required"],
            ["displayName", "note", "active"],
        )
        data = {"displayName": "Ana", "note": None}
        validate_example(data, source, components)
        with self.assertRaises(SchemaMetadataError):
            validate_example(data, target, components)
        encoded = msgspec.json.encode(PreviewIn(display_name="Ana", note=None))
        validate_example(msgspec.json.decode(encoded), target, components)
        for index in (-1, 1, True):
            with self.subTest(index=index), self.assertRaises(ValueError):
                schema_components([PreviewIn], output_indices=frozenset({index}))

    def testOutputReferencesAreLocalAndRecursive(self) -> None:
        """Split changed descendants and rewrite union mappings together.

        Returns
        -------
        None
            Preserve input links and resolve collisions with reserved names.
        """
        roots, components = schema_components(
            [_Page, list[_Page], _EntryOutput],
            output_indices=frozenset({1}),
        )
        self.assertEqual(
            set(components),
            {
                "_Page",
                "_PageOutput",
                "_Entry",
                "_EntryOutput",
                "_EntryOutput2",
                "_First",
            },
        )
        for name, leaf, ref in (
            ("_Page", "_Entry", roots[0]),
            ("_PageOutput", "_EntryOutput2", roots[1]["items"]),
        ):
            props = components[name]["properties"]
            self.assertEqual(ref, {"$ref": f"#/components/schemas/{name}"})
            self.assertEqual(props["children"]["items"], ref)
            mapping = props["item"]["discriminator"]["mapping"]
            self.assertEqual(mapping["3"], f"#/components/schemas/{leaf}")
            self.assertIn({"$ref": mapping["3"]}, props["item"]["anyOf"])
        self.assertEqual(components["_Entry"]["required"], ["type", "publicId"])
        self.assertEqual(components["_EntryOutput2"]["required"], ["type", "note"])
        data = msgspec.json.decode(msgspec.json.encode([_Page(_Entry(msgspec.UNSET))]))
        validate_example(data, roots[1], components)
        with self.assertRaises(SchemaMetadataError):
            validate_example(data[0], roots[0], components)

    def testOutputOnlyAndSharedComponents(self) -> None:
        """Avoid dead variants for one-way models or equal wire shapes.

        Returns
        -------
        None
            Rewire output-only mappings while preserving an unchanged subtree.
        """
        roots, components = schema_components(
            [PreviewIn, _Tree, _Output, _NoEffects],
            output_indices=frozenset({2, 3}),
        )
        self.assertEqual(
            set(components),
            {
                "PreviewIn",
                "PreviewInOutput",
                "_Tree",
                "_Color",
                "_Output",
                "_NoEffects",
            },
        )
        props = components["_Output"]["properties"]
        self.assertEqual(props["default"], roots[1])
        self.assertEqual(
            props["description"]["additionalProperties"]["items"]["$ref"],
            "#/components/schemas/PreviewInOutput",
        )
        self.assertEqual(
            components["_NoEffects"]["required"],
            ["quantity", "deferred", "optional"],
        )
        self.assertNotIn("private-", json.dumps(components))

    def testArrayOutputHasFixedWidth(self) -> None:
        """Enforce the number of positions actually written for an array struct.

        Returns
        -------
        None
            Allow shorter arrays only as input.
        """
        (source, target), components = schema_components(
            [_Row, _Row],
            output_indices=frozenset({1}),
        )
        validate_example([], source, components)
        data = msgspec.json.decode(msgspec.json.encode(_Row()))
        validate_example(data, target, components)
        for invalid in ([], [0, 0]):
            with self.subTest(invalid=invalid), self.assertRaises(SchemaMetadataError):
                validate_example(invalid, target, components)

    def testCompactOutputKeepsOrdinaryFactoryValues(self) -> None:
        """Distinguish native collection defaults from ordinary factories.

        Returns
        -------
        None
            Match the presence of keys without publishing literal defaults.
        """
        (root,), components = schema_components(
            [_Compact],
            output_indices=frozenset({0}),
        )
        self.assertEqual(set(components), {"_Compact"})
        self.assertEqual(components["_Compact"]["required"], ["integer"])
        self.assertNotIn("private-text", json.dumps(components))
        data = msgspec.json.decode(msgspec.json.encode(_Compact()))
        self.assertEqual(data, {"integer": 0})
        validate_example(data, root, components)

    def testOutputFieldExamplesUseFinalGraph(self) -> None:
        """Validate examples after directing each reference to its final schema.

        Returns
        -------
        None
            Allow omitted sentinels without rewriting references in example data.
        """
        data = {"type": 3, "note": None, "$ref": "#/components/schemas/_Entry"}
        annotated = Annotated[_Entry, msgspec.Meta(examples=[data])]
        roots, _ = schema_components(
            [_Entry, list[annotated]],
            output_indices=frozenset({1}),
        )
        self.assertEqual(roots[1]["items"]["examples"], [data])
        with self.assertRaises(SchemaMetadataError):
            schema_components([annotated])

    def testRecursiveSharedSchemaAndPropertyNames(self) -> None:
        """Keep shared references, reserved field names and encoded defaults.

        Returns
        -------
        None
            Match an actual serialized tree while omitting private annotations.
        """
        roots, components = schema_components([_Output, _Tree, list[_Tree]])
        self.assertEqual(set(components), {"_Output", "_Tree", "_Color", "PreviewIn"})
        self.assertEqual(roots[1], roots[2]["items"])
        tree = components["_Tree"]
        self.assertEqual(tree["properties"]["children"]["items"], roots[1])
        self.assertEqual(components["_Output"]["required"], ["default"])
        self.assertEqual(
            set(components["_Output"]["properties"]),
            {"default", "description"},
        )
        self.assertNotIn("private-", json.dumps(components))
        instance = _Tree(_Color.BLUE, [_Tree(_Color.RED)])
        example = msgspec.json.decode(msgspec.json.encode(instance))
        self.assertNotIn("children", example["children"][0])
        validate_example({"default": example}, roots[0], components)
        example["children"][0]["color"] = "missing"
        with self.assertRaises(SchemaMetadataError):
            validate_example({"default": example}, roots[0], components)

    def testNoApplicationEffects(self) -> None:
        """Avoid constructors, factories and business rules, including examples.

        Returns
        -------
        None
            Expose the canonical value expected after coercion.
        """
        with patch.object(Rule, "enforce") as rule:
            (root,), components = schema_components([_NoEffects])
            validate_example({"quantity": 3}, root, components)
            rule.assert_not_called()
        self.assertNotIn("private-", json.dumps(components))
        field = components["_NoEffects"]["properties"]["quantity"]
        self.assertEqual(field, {"type": "integer", "readOnly": True, "title": "Units"})
        with self.assertRaises(SchemaMetadataError):
            validate_example({"quantity": "3"}, root, components)

    def testExtraSchemaPolicy(self) -> None:
        """Reject fabricated constraints even behind container annotations.

        Returns
        -------
        None
            Allow an additional constraint only when it matches a native one.
        """
        for extra in (
            {"minLength": 4},
            {"minLength": True},
            {"$ref": "https://example.test/private"},
            {"$schema": "https://json-schema.org/draft/2020-12/schema"},
            {"x-mcp-header": "Auth"},
            {"writeOnly": 1},
            {"pattern": "^misleading$"},
        ):
            declaration = Annotated[
                str,
                msgspec.Meta(
                    min_length=1,
                    extra_json_schema=extra,
                ),
            ]
            with self.subTest(extra=extra), self.assertRaises(SchemaMetadataError):
                schema_components([list[declaration]])
        with self.assertRaises(SchemaMetadataError):
            schema_components([_FakeRestriction])
        good = Annotated[
            str,
            msgspec.Meta(
                min_length=1,
                extra_json_schema={
                    "minLength": 1,
                    "deprecated": False,
                },
            ),
        ]
        (field,), components = schema_components([good])
        self.assertEqual(field, {"type": "string", "minLength": 1, "deprecated": False})
        self.assertEqual(components, {})

    def testOneNativePass(self) -> None:
        """Share schema generation across repeated roots and extension controls.

        Returns
        -------
        None
            Avoid native generation altogether for an empty document.
        """
        with patch.object(
            msgspec.json,
            "schema_components",
            wraps=msgspec.json.schema_components,
        ) as native:
            self.assertEqual(schema_components([]), ((), {}))
            native.assert_not_called()
            roots, components = schema_components(
                [_NoEffects] * 1000,
                output_indices=frozenset(range(500)),
            )
            native.assert_called_once()
        self.assertEqual(len(roots), 1000)
        self.assertEqual(len(components), 2)
        self.assertNotEqual(roots[0], roots[-1])

    def testFieldExamplesAreDetached(self) -> None:
        """Isolate exported example containers from application declarations.

        Returns
        -------
        None
            Preserve the reviewed data across later list and mapping mutations.
        """
        meta = msgspec.Meta(examples=[{"name": "Ada"}])
        (root,), _ = schema_components([Annotated[dict[str, str], meta]])
        meta.examples[0]["name"] = "new"
        self.assertEqual(root["examples"], [{"name": "Ada"}])

    def testRejectCollisionsAndUnsupportedTypes(self) -> None:
        """Reject duplicate component names and arbitrary custom classes.

        Returns
        -------
        None
            Fail before exposing qualified names or opaque custom encodings.
        """
        first = msgspec.defstruct("Duplicate", [("first", str)], module="internal.a")
        second = msgspec.defstruct("Duplicate", [("second", int)], module="internal.b")
        for types in (
            [first, list[second]],
            [dict[int, str]],
            [MutableMapping[int, str]],
            [_Generic[int]],
            [Annotated[TestJsonSchema, msgspec.Meta(description="Hidden class")]],
        ):
            with self.subTest(types=types), self.assertRaises(ValueError) as error:
                schema_components(types)
            self.assertNotIn("internal.", str(error.exception))

    def testTaggedReferencesAndUnionExamples(self) -> None:
        """Match tagged alternatives through shared schema references.

        Returns
        -------
        None
            Keep JSON mapping keys as strings and the encoded tags as integers.
        """
        (root,), components = schema_components([_First | _Second])
        self.assertEqual(
            root["discriminator"]["mapping"],
            {"1": "#/components/schemas/_First", "2": "#/components/schemas/_Second"},
        )
        validate_example({"type": 1, "left": 1}, root, components)
        validate_example({"type": 2, "right": "ok"}, root, components)
        for invalid in ({"type": 2, "left": 1}, {"type": True, "left": 1}):
            with self.assertRaises(SchemaMetadataError):
                validate_example(invalid, root, components)

    def testRejectInvalidExamplesWithoutEchoingValues(self) -> None:
        """Check both declared examples and individual message samples.

        Returns
        -------
        None
            Reject mismatched data and non-JSON examples without echoing secrets.
        """
        declaration = Annotated[int, msgspec.Meta(examples=["sensitive"])]
        with self.assertRaises(SchemaMetadataError) as error:
            schema_components([list[declaration]])
        self.assertNotIn("sensitive", str(error.exception))
        bad: list[object] = []
        bad.append(bad)
        for invalid in (float("nan"), float("inf"), bad, b"x", {1: "sensitive"}):
            with self.assertRaises(SchemaMetadataError):
                validate_example(invalid, {}, {})
        with self.assertRaises(SchemaMetadataError):
            validate_example({}, {"$ref": "#/components/schemas/Unknown"}, {})

    def testNativeExampleSubset(self) -> None:
        """Match native scalar, tuple, array and mapping constraints.

        Returns
        -------
        None
            Check one valid and one invalid message for each schema family.
        """
        code = Annotated[str, msgspec.Meta(pattern="^[A-Z]+$", max_length=2)]
        number = Annotated[float, msgspec.Meta(gt=0, le=1, multiple_of=0.1)]
        pair = tuple[Literal[1, 2], str]
        for annotation, valid, invalid in (
            (dict[code, int], {"AB": 2}, {"ab": 1}),
            (dict[str, int], {"x": 2}, {"x": False}),
            (code, "A", "ABC"),
            (number, 0.3, 0.35),
            (pair, [1, "abc"], [False, "abc"]),
            (set[int], [1, 2], [1, 1]),
            (set[float], [1.0, 2.0], [1, 1.0]),
            (type(None), None, "null"),
            (bytes, "SGk=", "!"),
            (UUID, "11bb0000-1111-2222-3333-444455556666", "bad"),
        ):
            with self.subTest(annotation=annotation):
                (root,), components = schema_components([annotation])
                validate_example(valid, root, components)
                with self.assertRaises(SchemaMetadataError):
                    validate_example(invalid, root, components)
