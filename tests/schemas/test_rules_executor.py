# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.schemas.rules_executor``."""

from typing import Annotated
import msgspec
from orionis.schemas.entities.failure import ValidationFailure
from orionis.schemas.metadata import Message, Title
from orionis.schemas.rule import Rule
from orionis.schemas.rules_executor import (
    _PLAN_CACHE,
    _build_plan,
    _collect_nested,
    _collect_with_plan,
    _type_contains_nested,
    _warm_child_plan,
)
from orionis.schemas.schema import Schema
from orionis.test import TestCase

# ---------------------------------------------------------------------------
# Rule and schema fixtures
# ---------------------------------------------------------------------------


class _RejectRule(Rule):
    """Provide a rule rejecting every value it inspects."""

    __code__ = "reject"
    __message__ = "Rejected."

    async def enforce(
        self,
        _field: str,
        _value: object,
        _instance: object,
    ) -> bool:
        """
        Reject every value.

        Parameters
        ----------
        _field : str
            Field name associated with the value.
        _value : object
            Value under validation.
        _instance : object
            Owner of the field value.

        Returns
        -------
        bool
            Always ``False``.
        """
        return False


class _AcceptRule(Rule):
    """Provide a rule accepting every value it inspects."""

    __code__ = "accept"
    __message__ = "Accepted."

    async def enforce(
        self,
        _field: str,
        _value: object,
        _instance: object,
    ) -> bool:
        """
        Accept every value.

        Parameters
        ----------
        _field : str
            Field name associated with the value.
        _value : object
            Value under validation.
        _instance : object
            Owner of the field value.

        Returns
        -------
        bool
            Always ``True``.
        """
        return True


class _RejectingChild(Schema):
    """Declare ``code`` as a schema field."""

    code: Annotated[str, _RejectRule()]


class _PlainSchema(Schema):
    """Declare ``name`` as a schema field."""

    name: str


class _ParentSchema(Schema):
    """Declare ``child`` and ``label`` as schema fields."""

    child: _RejectingChild
    label: str


class _OptionalParentSchema(Schema):
    """Declare ``child`` as a schema field."""

    child: _RejectingChild | None


class _MessageWithRuleSchema(Schema):
    """Declare ``code`` as a schema field."""

    code: Annotated[str, Message("Code must be a string."), _AcceptRule()]


def _uncached_struct(name: str, meta: dict[str, list[object]] | None = None) -> type:
    """
    Build a struct that mimics a schema without a cached validation plan.

    Parameters
    ----------
    name : str
        Class name given to the generated struct.
    meta : dict[str, list[object]] | None
        Orionis metadata attached to the struct, keyed by field name.

    Returns
    -------
    type
        Freshly created struct class absent from the plan cache.
    """
    klass = msgspec.defstruct(name, [("code", str)])
    klass.__orionis_meta__ = {} if meta is None else meta
    return klass


class _PlanTestCase(TestCase):
    """Restore shared plan ownership after each cache inspection."""

    def setUp(self) -> None:
        """Save the previously published plans before creating local schemas.

        Returns
        -------
        None
            Prepare ``_original_plans`` for the test.
        """
        self._original_plans = _PLAN_CACHE.copy()
        self.addCleanup(self._restorePlans)

    def _restorePlans(self) -> None:
        """Restore the cache entries and ordering that preceded this test.

        Returns
        -------
        None
            No return value.
        """
        _PLAN_CACHE.clear()
        _PLAN_CACHE.update(self._original_plans)


class TestTypeContainsNested(_PlanTestCase):
    """Test ``_type_contains_nested``."""

    def testDirectSchemaIsDetected(self) -> None:
        """Detect a bare schema annotation as nested.

        Validates the marker attribute lookup used by the plan builder.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(_type_contains_nested(_RejectingChild))

    def testUnionMemberIsDetected(self) -> None:
        """Detect a schema declared inside a union annotation.

        Validates that optional nested schemas are still traversed.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(_type_contains_nested(_RejectingChild | None))

    def testAnnotatedWrapperIsUnwrapped(self) -> None:
        """Detect a schema wrapped in an Annotated alias.

        Validates that metadata never hides the wrapped schema.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(_type_contains_nested(Annotated[_RejectingChild, Title("C")]))

    def testPlainAnnotationsAreNotNested(self) -> None:
        """Reject annotations carrying no schema at all.

        Validates that scalar and scalar-union fields are skipped.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(_type_contains_nested(str))
        self.assertFalse(_type_contains_nested(int | str))


class TestWarmChildPlan(_PlanTestCase):
    """Test ``_warm_child_plan``."""

    def testDirectSchemaPlanIsBuilt(self) -> None:
        """Build the plan of a nested schema declared directly.

        Validates the eager warm-up performed while building a parent plan.

        Returns
        -------
        None
            No return value.
        """
        klass = _uncached_struct("_WarmDirect")
        self.assertNotIn(klass, _PLAN_CACHE)
        _warm_child_plan(klass)
        self.assertIn(klass, _PLAN_CACHE)

    def testUnionMemberPlanIsBuilt(self) -> None:
        """Build the plan of a nested schema declared inside a union.

        Validates that optional nested schemas are warmed up as well.

        Returns
        -------
        None
            No return value.
        """
        klass = _uncached_struct("_WarmUnion")
        self.assertNotIn(klass, _PLAN_CACHE)
        _warm_child_plan(klass | None)
        self.assertIn(klass, _PLAN_CACHE)

    def testAnnotatedChildPlanIsBuilt(self) -> None:
        """Warm nested plans through annotated and optional field types.

        Returns
        -------
        None
            No return value.
        """
        direct = _uncached_struct("_WarmAnnotated")
        optional = _uncached_struct("_WarmAnnotatedOptional")
        union_member = _uncached_struct("_WarmAnnotatedUnionMember")
        _warm_child_plan(Annotated[direct, Title("Child")])
        _warm_child_plan(Annotated[optional | None, Title("Optional child")])
        _warm_child_plan(Annotated[union_member, Title("Union child")] | None)
        self.assertIn(direct, _PLAN_CACHE)
        self.assertIn(optional, _PLAN_CACHE)
        self.assertIn(union_member, _PLAN_CACHE)

    def testCachedPlanIsReused(self) -> None:
        """Keep the cached plan when the schema was already warmed up.

        Validates that warming twice never rebuilds the plan.

        Returns
        -------
        None
            No return value.
        """
        cached = _PLAN_CACHE[_RejectingChild]
        _warm_child_plan(_RejectingChild)
        self.assertIs(_PLAN_CACHE[_RejectingChild], cached)

    def testUnrelatedAnnotationIsIgnored(self) -> None:
        """Skip annotations that declare no schema.

        Validates that scalar annotations never reach the cache.

        Returns
        -------
        None
            No return value.
        """
        _warm_child_plan(str)
        self.assertNotIn(str, _PLAN_CACHE)


class TestBuildPlan(_PlanTestCase):
    """Test ``_build_plan``."""

    def testPlanIsCachedAtClassCreation(self) -> None:
        """Cache the validation plan when the schema class is created.

        Validates the pre-build performed by the schema metaclass.

        Returns
        -------
        None
            No return value.
        """
        self.assertIn(_RejectingChild, _PLAN_CACHE)

    def testPlanEntryDescribesTheRuledField(self) -> None:
        """Describe name, dotted prefix and validators of a ruled field.

        Validates the shape of the tuple consumed by the hot loop.

        Returns
        -------
        None
            No return value.
        """
        name, dotted, getter, validators, is_nested = _PLAN_CACHE[_RejectingChild][0]
        self.assertEqual(name, "code")
        self.assertEqual(dotted, "code.")
        self.assertEqual(getter(_RejectingChild(code="abc")), "abc")
        self.assertEqual(len(validators), 1)
        self.assertFalse(is_nested)

    def testFieldsWithoutRulesOrNestingAreSkipped(self) -> None:
        """Produce an empty plan for a schema declaring no rules.

        Validates that plain schemas add no executable rule traversal entries.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(_PLAN_CACHE[_PlainSchema], ())

    def testNestedFieldIsFlaggedWithoutValidators(self) -> None:
        """Flag a nested field for traversal without binding validators.

        Validates that nesting alone keeps the field in the plan.

        Returns
        -------
        None
            No return value.
        """
        entries = {entry[0]: entry for entry in _PLAN_CACHE[_ParentSchema]}
        self.assertIn("child", entries)
        self.assertEqual(entries["child"][3], ())
        self.assertTrue(entries["child"][4])
        self.assertNotIn("label", entries)

    def testValidationMetadataIsNotExecutable(self) -> None:
        """Ignore validation metadata while collecting executable rules.

        Validates that only Rule instances become bound validators.

        Returns
        -------
        None
            No return value.
        """
        entry = _PLAN_CACHE[_MessageWithRuleSchema][0]
        self.assertEqual(len(entry[3]), 1)

    def testUnsupportedMetadataRaisesTypeError(self) -> None:
        """Reject metadata that is neither a rule nor validation metadata.

        Validates the fail-fast guard applied while building a plan.

        Returns
        -------
        None
            No return value.
        """
        klass = _uncached_struct("_BadMeta", {"code": [object()]})
        with self.assertRaises(TypeError):
            _build_plan(klass)


class TestCollectNested(_PlanTestCase):
    """Test ``_collect_nested``."""

    async def testUncachedChildPlanIsBuiltOnDemand(self) -> None:
        """Build the child plan when the nested type is not cached yet.

        Validates the cache-miss branch of the nested traversal.

        Returns
        -------
        None
            No return value.
        """
        klass = _uncached_struct("_NestedColdPlan")
        failures: list[ValidationFailure] = []
        await _collect_nested(klass(code="abc"), "child.", failures)
        self.assertIn(klass, _PLAN_CACHE)
        self.assertEqual(failures, [])

    async def testChildFailuresAreQualifiedWithThePrefix(self) -> None:
        """Prefix nested failures with the dotted path of the parent field.

        Validates the path composition applied to child failures.

        Returns
        -------
        None
            No return value.
        """
        failures: list[ValidationFailure] = []
        await _collect_nested(_RejectingChild(code="abc"), "child.", failures)
        self.assertEqual(len(failures), 1)
        self.assertIsInstance(failures[0], ValidationFailure)
        self.assertEqual(failures[0].field, "child.code")


class TestCollectWithPlan(_PlanTestCase):
    """Test ``_collect_with_plan``."""

    async def testNestedFailuresAreAccumulated(self) -> None:
        """Accumulate failures found inside a nested schema.

        Validates that the parent plan drives the nested traversal.

        Returns
        -------
        None
            No return value.
        """
        instance = _ParentSchema(child=_RejectingChild(code="abc"), label="ok")
        failures: list[ValidationFailure] = []
        await _collect_with_plan(_PLAN_CACHE[_ParentSchema], instance, "", failures)
        self.assertEqual([f.field for f in failures], ["child.code"])

    async def testNoneNestedValueIsSkipped(self) -> None:
        """Skip traversal when the nested value is None.

        Validates that optional nested schemas never raise on absence.

        Returns
        -------
        None
            No return value.
        """
        instance = _OptionalParentSchema(child=None)
        failures: list[ValidationFailure] = []
        await _collect_with_plan(
            _PLAN_CACHE[_OptionalParentSchema],
            instance,
            "",
            failures,
        )
        self.assertEqual(failures, [])

    async def testEveryFailingRuleIsReported(self) -> None:
        """Report every rule failure instead of stopping at the first one.

        Validates the accumulating behaviour of the inner loop.

        Returns
        -------
        None
            No return value.
        """

        class MultipleRules(Schema):
            """Declare ``code`` as a schema field."""

            code: Annotated[str, _RejectRule(), _RejectRule(message="Rejected again.")]

        instance = MultipleRules(code="abc")
        failures: list[ValidationFailure] = []
        plan = _PLAN_CACHE[MultipleRules]
        await _collect_with_plan(plan, instance, "", failures)
        await _collect_with_plan(plan, instance, "other.", failures)
        self.assertEqual(
            [(f.field, f.message) for f in failures],
            [
                ("code", "Rejected."),
                ("code", "Rejected again."),
                ("other.code", "Rejected."),
                ("other.code", "Rejected again."),
            ],
        )
        self.assertEqual({f.rule for f in failures}, {"reject"})
