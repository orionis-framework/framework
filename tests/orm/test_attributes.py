# ruff: noqa: DTZ001, PT009, PT027, S105, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Exercise required hook signatures, synthetic secrets, and declared column names.
"""Exercise ``orionis.orm.attributes``."""

from __future__ import annotations
import uuid
import pendulum
from datetime import UTC, date, datetime
from typing import ClassVar
from unittest.mock import patch
import tests.orm.test_events as feature_fixtures
import tests.orm.test_state as state_fixtures
from orionis.orm import Integer, Model, StrictJson, String, Text
from orionis.orm.attributes import get_cast_handler, serialize_for_storage
from orionis.orm.exceptions import OrmException
from orionis.orm.schema.types import Uuid
from orionis.support.facades import DateTime
from orionis.test import TestCase


class _Doc(Model):
    """Declare ``_Doc`` as a model with ``casts``."""

    id = Integer().primary().autoIncrement()
    body = Text().nullable()
    payload = StrictJson().nullable()
    token = Uuid().nullable()
    label = String().nullable()

    casts: ClassVar[dict[str, str]] = {"body": "json"}


class TestCastHandlers(TestCase):
    """
    Verify ORM attribute casts.

    Exercise supported Python inputs, wire formats and conversion errors.
    """

    def testIntAndFloatCasts(self) -> None:
        """Cast textual and numeric inputs to int and float.

        Validates the numeric cast handlers.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(get_cast_handler("int")("42"), 42)
        self.assertEqual(get_cast_handler("float")("2.5"), 2.5)

    def testBoolCastHandlesTextualForms(self) -> None:
        """Interpret common textual forms as booleans.

        Validates the truthy string table and fallbacks.

        Returns
        -------
        None
            No return value.
        """
        handler = get_cast_handler("bool")
        for truthy in ("1", "true", "YES", " on "):
            self.assertTrue(handler(truthy))
        for falsy in ("0", "false", "off", ""):
            self.assertFalse(handler(falsy))
        self.assertTrue(handler(1))
        self.assertFalse(handler(0))

    def testDatetimeCastAcceptsMultipleShapes(self) -> None:
        """
        Convert datetimes, ISO strings and POSIX timestamps to application time.

        Returns
        -------
        None
            No return value.
        """
        handler = get_cast_handler("datetime")
        timezone = "America/Bogota"
        cases = (
            (datetime(2026, 7, 24, 15, 30, tzinfo=UTC), "2026-07-24T10:30:00-05:00"),
            ("2026-07-24T10:30:00", "2026-07-24T10:30:00-05:00"),
            ("2026-07-24T17:30:00+02:00", "2026-07-24T10:30:00-05:00"),
            (0, "1969-12-31T19:00:00-05:00"),
            (0.5, "1969-12-31T19:00:00.500000-05:00"),
        )
        with patch.object(DateTime, "getTimezone", return_value=timezone):
            for value, expected in cases:
                with self.subTest(value=value):
                    result = handler(value)
                    self.assertIsInstance(result, pendulum.DateTime)
                    self.assertEqual(result.timezone_name, timezone)
                    self.assertEqual(result.isoformat(), expected)

    def testDateCastAcceptsMultipleShapes(self) -> None:
        """
        Extract the local date and preserve plain dates and ISO date strings.

        Returns
        -------
        None
            No return value.
        """
        handler = get_cast_handler("date")
        today = date(2026, 7, 24)
        self.assertEqual(handler("2026-07-24"), today)
        self.assertEqual(handler(today), today)
        moment = datetime(2026, 7, 24, 8, 0)
        self.assertEqual(handler(moment), today)
        with patch.object(DateTime, "getTimezone", return_value="America/Bogota"):
            midnight = datetime(2026, 7, 24, 2, tzinfo=UTC)
            self.assertEqual(handler(midnight), date(2026, 7, 23))
            self.assertEqual(handler(today), today)

    def testJsonCastDecodesStringsOnly(self) -> None:
        """Decode JSON strings and pass decoded structures through.

        Validates the JSON cast idempotency.

        Returns
        -------
        None
            No return value.
        """
        handler = get_cast_handler("json")
        self.assertEqual(handler('{"a": 1}'), {"a": 1})
        self.assertEqual(handler(b"[1, 2]"), [1, 2])
        self.assertEqual(handler({"a": 1}), {"a": 1})

    def testUuidCastAcceptsStringAndInstance(self) -> None:
        """Cast UUIDs from strings and pass instances through.

        Validates the UUID cast idempotency.

        Returns
        -------
        None
            No return value.
        """
        handler = get_cast_handler("uuid")
        value = uuid.uuid4()
        self.assertIs(handler(value), value)
        self.assertEqual(handler(str(value)), value)

    def testUnsupportedCastRaises(self) -> None:
        """Raise OrmException for unsupported cast names.

        Validates the cast registry guard.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(OrmException):
            get_cast_handler("decimal128")

    def testGetCastHandlerNormalizesCaseAndWhitespace(self) -> None:
        """Normalize cast names before looking them up in the registry.

        Validates that surrounding whitespace and casing never prevent
        a declared cast from resolving to its handler.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(get_cast_handler(" INT "), get_cast_handler("int"))
        self.assertIs(get_cast_handler("Bool"), get_cast_handler("bool"))


class TestSerializeForStorage(TestCase):
    """Test ``serialize_for_storage``."""

    def testJsonStructureOnNonJsonColumnIsDumped(self) -> None:
        """Serialize structures targeting non-JSON columns to strings.

        Validates the storage-side JSON encoding rule.

        Returns
        -------
        None
            No return value.
        """
        meta = _Doc.__meta__
        result = serialize_for_storage(meta, {"body": {"a": 1}})
        self.assertEqual(result["body"], '{"a": 1}')

    def testStructureOnJsonColumnPassesThrough(self) -> None:
        """Keep structures intact when the column is a JSON column.

        Validates the JSON column passthrough.

        Returns
        -------
        None
            No return value.
        """
        meta = _Doc.__meta__
        payload = {"a": 1}
        result = serialize_for_storage(meta, {"payload": payload})
        self.assertIs(result["payload"], payload)

    def testUuidOnNonUuidColumnIsStringified(self) -> None:
        """Serialize UUIDs targeting non-UUID columns to strings.

        Validates the storage-side UUID encoding rule.

        Returns
        -------
        None
            No return value.
        """
        meta = _Doc.__meta__
        value = uuid.uuid4()
        result = serialize_for_storage(meta, {"label": value})
        self.assertEqual(result["label"], str(value))

    def testUuidOnUuidColumnPassesThrough(self) -> None:
        """Keep UUID instances intact for UUID columns.

        Validates the UUID column passthrough.

        Returns
        -------
        None
            No return value.
        """
        meta = _Doc.__meta__
        value = uuid.uuid4()
        result = serialize_for_storage(meta, {"token": value})
        self.assertIs(result["token"], value)

    def testNoneAndUnknownColumnsPassThrough(self) -> None:
        """Keep None values and unknown columns untouched.

        Validates the serialization fallbacks.

        Returns
        -------
        None
            No return value.
        """
        meta = _Doc.__meta__
        result = serialize_for_storage(meta, {"body": None, "ghost": 5})
        self.assertIsNone(result["body"])
        self.assertEqual(result["ghost"], 5)


class TestAttributeHelpers(TestCase):
    """Test attribute helpers."""

    def testGetAttributeReturnsDefaultWhenAbsent(self) -> None:
        """Return the provided default for missing attributes.

        Validates the getAttribute fallback.

        Returns
        -------
        None
            No return value.
        """
        doc = _Doc()
        self.assertIsNone(doc.getAttribute("label"))
        self.assertEqual(doc.getAttribute("label", "n/a"), "n/a")

    def testSetAttributeAppliesDeclaredCast(self) -> None:
        """Apply declared casts on direct attribute assignment.

        Validates the assignment-time cast path.

        Returns
        -------
        None
            No return value.
        """
        doc = _Doc()
        doc.body = '{"k": true}'
        self.assertEqual(doc.body, {"k": True})

    def testSerializeMatchesToDict(self) -> None:
        """Keep serialize() aligned with toDict().

        Validates the collection serialization hook.

        Returns
        -------
        None
            No return value.
        """
        doc = _Doc({"label": "x"})
        self.assertEqual(doc.serialize(), doc.toDict())


class TestAccessorsAndMutators(feature_fixtures._ModelFeatureTestCase):
    """Exercise attribute transformation on read and write."""

    async def testAccessorTransformsStoredValue(self) -> None:
        """Serve a stored value through its accessor.

        Validates ``get<Name>Attribute``.

        Returns
        -------
        None
            No return value.
        """
        await self.seed()
        account = await feature_fixtures.Account.query().firstOrFail()
        self.assertEqual(account.role, "ADMIN")
        self.assertEqual(account.getOriginal("role"), "admin")

    async def testMutatorTransformsAssignedValue(self) -> None:
        """Transform a value before it is stored.

        Validates ``set<Name>Attribute``.

        Returns
        -------
        None
            No return value.
        """
        account = feature_fixtures.Account({"first_name": "Cid", "last_name": "Kane"})
        account.secret = "plain"
        self.assertEqual(account.getOriginal("secret"), None)
        self.assertEqual(account._attributes["secret"], "nialp")

    async def testComputedAttributeNeedsNoColumn(self) -> None:
        """Expose an attribute backed only by an accessor.

        Validates accessor-only attributes.

        Returns
        -------
        None
            No return value.
        """
        await self.seed()
        account = await feature_fixtures.Account.query().firstOrFail()
        self.assertEqual(account.display_name, "Ada Lovelace")

    async def testAppendsAreSerializedAndHiddenIsHonored(self) -> None:
        """Add appended attributes and drop hidden ones on serialization.

        Validates ``appends`` together with ``hidden``.

        Returns
        -------
        None
            No return value.
        """
        await self.seed()
        account = await feature_fixtures.Account.query().firstOrFail()
        data = account.toDict()
        self.assertEqual(data["display_name"], "Ada Lovelace")
        self.assertEqual(data["role"], "ADMIN")
        self.assertNotIn("secret", data)


class TestSerializationIsolation(TestCase):
    """Exercise attribute state and serialization without database access."""

    def testSerializationReturnsIndependentMapping(self) -> None:
        """Keep serialization result edits outside the attribute store.

        Returns
        -------
        None
            No return value.
        """
        record = state_fixtures._Record({"name": "original"})
        result = record.toDict()
        result["name"] = "changed"
        self.assertEqual(record.name, "original")
        values = {"name": "original", "unknown": {"nested": True}}
        stored = serialize_for_storage(record.__meta__, values)
        self.assertEqual(stored, values)
        self.assertIsNot(stored, values)
