# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.schemas.schema``."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, get_args, get_origin
from uuid import UUID
import msgspec
from orionis.schemas.constraints import (
    GreaterThan,
    MinLength,
    StrongPassword,
)
from orionis.schemas.metadata import Description, Message, Title
from orionis.schemas.schema import Schema, SchemaMeta
from orionis.test import TestCase

# ---------------------------------------------------------------------------
# Schema fixtures
# ---------------------------------------------------------------------------


class _BasicSchema(Schema):
    """Declare ``name`` and ``age`` as schema fields."""

    name: str
    age: int


class _DefaultSchema(Schema):
    """Declare ``label`` and ``count`` as schema fields."""

    label: str = "default"
    count: int = 0


class _AnnotatedSchema(Schema):
    """Declare ``score`` as a schema field."""

    score: Annotated[int, GreaterThan(0)]


class _WithDocMetaSchema(Schema):
    """Declare ``name`` as a schema field."""

    name: Annotated[str, Title("Full name"), Description("The person's full name.")]


class _RuleSchema(Schema):
    """Declare ``password`` as a schema field."""

    password: Annotated[str, StrongPassword()]


class _MultiAnnotationSchema(Schema):
    """Declare ``token`` as a schema field."""

    token: Annotated[str, MinLength(4), Message("Token too short.")]


class _NestedChild(Schema):
    """Declare ``city`` as a schema field."""

    city: str


class _ParentWithNested(Schema):
    """Declare ``child`` and ``count`` as schema fields."""

    child: _NestedChild
    count: int


class _ValueSchema(Schema):
    """Declare ``value`` as a schema field."""

    value: object


class _PlainStruct(msgspec.Struct, rename="camel", tag="location", omit_defaults=True):
    """Declare ``_PlainStruct`` as a record with ``city_name`` and ``country_code``."""

    city_name: str
    country_code: str = "PE"


class _FieldlessSchema(Schema):
    """Declare a schema without any fields."""



class _DoubleMessageSchema(Schema):
    """Declare ``code`` as a schema field."""

    code: Annotated[str, Message("First message."), Message("Second message.")]


class TestSchemaMeta(TestCase):
    """Test ``SchemaMeta``."""

    def testSchemaSubclassUsesSchemaMeta(self) -> None:
        """Confirm that Schema subclasses have SchemaMeta as their metaclass.

        Validates that user-defined Schema subclasses are processed by
        the SchemaMeta metaclass pipeline.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(_BasicSchema, SchemaMeta)

    def testSimpleSchemaHasNoOrionisMetaEntries(self) -> None:
        """Confirm plain Schema fields produce an empty __orionis_meta__.

        Validates that fields without Annotated metadata do not create
        entries in the __orionis_meta__ dictionary.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(_BasicSchema.__orionis_meta__, {})
        self.assertEqual(_BasicSchema.__orionis_constraints__, {})

    def testAnnotatedConstraintIsEnforced(self) -> None:
        """Confirm Annotated constraints are enforced during schema validation.

        Validates that a GreaterThan(0) constraint rejects non-positive
        integers at the msgspec conversion level, demonstrating that the
        SchemaMeta pipeline compiled the constraint correctly.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(msgspec.ValidationError):
            msgspec.convert({"score": -1}, type=_AnnotatedSchema)

    def testDocumentMetadataCompiledIntoMsgspecMeta(self) -> None:
        """Confirm documentation metadata is compiled into the field's msgspec.Meta.

        Validates that Title and Description annotations are compiled by the
        SchemaMeta pipeline so the resulting struct field carries the
        corresponding msgspec.Meta attributes.

        Returns
        -------
        None
            No return value.
        """
        fields = {f.name: f for f in msgspec.structs.fields(_WithDocMetaSchema)}
        self.assertIn("name", fields)
        field_type = fields["name"].type
        # The field type must be Annotated wrapping a msgspec.Meta
        origin = get_origin(field_type)
        self.assertIs(origin, Annotated)
        args = get_args(field_type)
        meta_objs = [a for a in args[1:] if isinstance(a, msgspec.Meta)]
        self.assertTrue(len(meta_objs) > 0)
        self.assertEqual(meta_objs[0].title, "Full name")

    def testSchemaIsMsgspecStruct(self) -> None:
        """Confirm Schema subclasses are also msgspec.Struct instances.

        Validates that the Schema base class inherits from msgspec.Struct
        and instances pass isinstance checks accordingly.

        Returns
        -------
        None
            No return value.
        """
        instance = _BasicSchema(name="Alice", age=30)
        self.assertIsInstance(instance, msgspec.Struct)

    def testSchemaWithDefaultsIsCreatable(self) -> None:
        """Instantiate a Schema with default field values without arguments.

        Validates that default values on Schema fields are respected by
        the msgspec.Struct machinery.

        Returns
        -------
        None
            No return value.
        """
        instance = _DefaultSchema()
        self.assertEqual(instance.label, "default")
        self.assertEqual(instance.count, 0)

    def testCustomRuleMetadataAppendedInOrionisMeta(self) -> None:
        """Confirm that custom Rule instances appear in __orionis_meta__.

        Validates that a StrongPassword() rule attached via Annotated is
        collected into the class-level __orionis_meta__ for the field.

        Returns
        -------
        None
            No return value.
        """
        meta = _RuleSchema.__orionis_meta__
        self.assertIn("password", meta)
        rule_types = [type(item) for item in meta["password"]]
        self.assertIn(StrongPassword, rule_types)

    def testMessageMetadataStoredInOrionisConstraints(self) -> None:
        """Confirm Message metadata is stored in __orionis_constraints__.

        Validates that a Message() annotation is extracted by the SchemaMeta
        pipeline and stored under __orionis_constraints__ with the 'type'
        key rather than in __orionis_meta__.

        Returns
        -------
        None
            No return value.
        """
        constraints = _MultiAnnotationSchema.__orionis_constraints__
        self.assertIn("token", constraints)
        self.assertIn("type", constraints["token"])
        self.assertEqual(constraints["token"]["type"], "Token too short.")

    def testNestedSchemaBuildsMetaForParent(self) -> None:
        """Confirm that nested Schema fields are processed by SchemaMeta.

        Validates that __orionis_meta__ and __orionis_constraints__ are
        present on a parent schema containing a nested schema field.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(hasattr(_ParentWithNested, "__orionis_meta__"))
        self.assertTrue(hasattr(_ParentWithNested, "__orionis_constraints__"))

    def testSchemaWithoutAnnotationsIsBuilt(self) -> None:
        """Build a schema declaring no annotated field at all.

        Validates that the metaclass tolerates a missing annotation
        callback instead of assuming every class declares fields.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(_FieldlessSchema.__orionis_meta__, {})
        self.assertEqual(_FieldlessSchema.__orionis_constraints__, {})
        self.assertEqual(msgspec.structs.fields(_FieldlessSchema), ())

    def testOnlyTheFirstMessageMetadataIsKept(self) -> None:
        """Keep the first Message annotation when several are declared.

        Validates the single-pass classification of field metadata.

        Returns
        -------
        None
            No return value.
        """
        constraints = _DoubleMessageSchema.__orionis_constraints__
        self.assertEqual(constraints["code"]["type"], "First message.")


class TestSchemaInstantiation(TestCase):
    """Test schema instantiation."""

    def testDirectInstantiationWithKeywordArguments(self) -> None:
        """Instantiate a Schema directly with keyword arguments.

        Validates that Schema subclasses can be constructed via keyword
        arguments without the Validator utility.

        Returns
        -------
        None
            No return value.
        """
        instance = _BasicSchema(name="Carol", age=28)
        self.assertEqual(instance.name, "Carol")
        self.assertEqual(instance.age, 28)

    def testSchemaFieldsAreAccessible(self) -> None:
        """Access Schema field values via attribute notation.

        Validates that declared fields are readable as standard Python
        attributes after construction.

        Returns
        -------
        None
            No return value.
        """
        instance = _DefaultSchema(label="custom", count=5)
        self.assertEqual(instance.label, "custom")
        self.assertEqual(instance.count, 5)


class TestSchemaInvalidCustomRule(TestCase):
    """Test schema invalid custom rule."""

    def testUnsupportedMetadataObjectRaisesTypeError(self) -> None:
        """Raise TypeError when an unsupported metadata object is used in Annotated.

        Validates that attaching an object that is neither a Rule nor a
        ValidationMetadata instance to a field raises TypeError during
        class creation.

        Returns
        -------
        None
            No return value.
        """

        class _BadMeta:
            """Provide unsupported metadata for schema construction."""


        with self.assertRaises(TypeError):

            class _BadSchema(Schema):
                """Declare ``field`` as a schema field."""

                field: Annotated[str, _BadMeta()]


class TestSchemaToDict(TestCase):
    """Test schema to dict."""

    def testToDictReturnsEveryField(self) -> None:
        """Convert a schema instance into a plain dictionary.

        Validates that every declared field reaches the returned mapping.

        Returns
        -------
        None
            No return value.
        """
        result = _BasicSchema(name="Alice", age=30).toDict()
        self.assertEqual(result, {"name": "Alice", "age": 30})

    def testToDictReflectsDefaultValues(self) -> None:
        """Include default field values in the converted dictionary.

        Validates that unset fields are exported with their fallback.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(_DefaultSchema().toDict(), {"label": "default", "count": 0})

    def testToDictConvertsNestedSchemas(self) -> None:
        """Convert nested schema values into dictionaries.

        Validates that nested schemas are recursively converted.

        Returns
        -------
        None
            No return value.
        """
        instance = _ParentWithNested(child=_NestedChild(city="Lima"), count=1)
        self.assertEqual(
            instance.toDict(),
            {"child": {"city": "Lima"}, "count": 1},
        )

    def testToDictConvertsMultipleSchemaLevels(self) -> None:
        """
        Convert schemas nested more than one level deep.

        Returns
        -------
        None
            No return value.
        """
        instance = _ValueSchema(
            value=_ParentWithNested(child=_NestedChild(city="Lima"), count=1),
        )
        self.assertEqual(
            instance.toDict(),
            {"value": {"child": {"city": "Lima"}, "count": 1}},
        )

    def testToDictConvertsPlainStructsWithoutEncodingFields(self) -> None:
        """
        Retain Python field names and defaults without adding struct tags.

        Returns
        -------
        None
            No return value.
        """
        instance = _ValueSchema(value=_PlainStruct(city_name="Lima"))
        self.assertEqual(
            instance.toDict(),
            {"value": {"city_name": "Lima", "country_code": "PE"}},
        )

    def testToDictConvertsStructsInsideContainers(self) -> None:
        """
        Traverse mixed containers while preserving their types and keys.

        Returns
        -------
        None
            No return value.
        """
        child = _NestedChild(city="Lima")
        plain = _PlainStruct(city_name="Paris", country_code="FR")
        child_dict = {"city": "Lima"}
        plain_dict = {"city_name": "Paris", "country_code": "FR"}
        cases: tuple[tuple[str, object, object], ...] = (
            ("list", [child, plain], [child_dict, plain_dict]),
            ("tuple", (child, plain), (child_dict, plain_dict)),
            (
                "dict",
                {1: child, ("location", 2): plain},
                {1: child_dict, ("location", 2): plain_dict},
            ),
            (
                "mixed",
                [{"children": (child, [plain])}],
                [{"children": (child_dict, [plain_dict])}],
            ),
            ("empty-list", [], []),
            ("empty-tuple", (), ()),
            ("empty-dict", {}, {}),
        )
        for name, value, expected in cases:
            with self.subTest(container=name):
                result = _ValueSchema(value=value).toDict()
                self.assertEqual(result, {"value": expected})
                self.assertIs(type(result["value"]), type(value))

    def testToDictPreservesOtherValues(self) -> None:
        """
        Leave scalar and unsupported object values unchanged.

        Returns
        -------
        None
            No return value.
        """
        values = (
            None,
            True,
            7,
            1.25,
            "text",
            b"raw",
            datetime(2026, 1, 1, tzinfo=UTC),
            Decimal("1.20"),
            UUID(int=1),
            object(),
        )
        for value in values:
            with self.subTest(value_type=type(value).__name__):
                self.assertIs(_ValueSchema(value=value).toDict()["value"], value)

    def testToDictDoesNotMutateSourceOrReuseConvertedContainers(self) -> None:
        """
        Keep source references intact and return independent converted data.

        Returns
        -------
        None
            No return value.
        """
        child = _NestedChild(city="Lima")
        source = {"children": [child]}
        instance = _ValueSchema(value=source)

        result = instance.toDict()

        self.assertIs(instance.value, source)
        self.assertIs(source["children"][0], child)
        child.city = "Cusco"
        source["children"].append(_NestedChild(city="Quito"))
        self.assertEqual(result, {"value": {"children": [{"city": "Lima"}]}})
        self.assertEqual(
            instance.toDict(),
            {"value": {"children": [{"city": "Cusco"}, {"city": "Quito"}]}},
        )

    def testToDictConvertsFieldlessSchemas(self) -> None:
        """
        Return an empty dictionary for a schema without fields.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(_FieldlessSchema().toDict(), {})
