# ruff: noqa: PLR2004, PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.support.types.collection``."""

import inspect
from itertools import permutations
from types import SimpleNamespace
from orionis.support.types.collection import Collection
from orionis.support.types.contracts.collection import ICollection
from orionis.test import TestCase


class _TrackedInt(int):
    """
    Count candidate comparisons without relying on timing thresholds.

    Retain integer hashing so disjoint ranges can use an index.
    """

    comparisons = 0
    __hash__ = int.__hash__

    def __eq__(self, other: object) -> bool:
        """
        Record one equality check and compare using integer semantics.

        Parameters
        ----------
        other : object
            Value compared with the candidate.

        Returns
        -------
        bool
            Native integer comparison result.
        """
        self.comparisons += 1
        return super().__eq__(other)


class TestCollection(TestCase):
    """Test ``Collection``."""

    def testAggregatesPreferLiteralDictionaryKeys(self) -> None:
        """
        Read literal fields without leaking dictionary methods into aggregates.

        Returns
        -------
        None
            Check collisions, missing keys, zero, null and object attributes.
        """
        for key in ("items", "keys", "values", "get", "", "a.b", "*"):
            with self.subTest(key=key):
                rows = Collection([{key: 2}, {}, {key: 4}, {key: 0}])
                self.assertEqual(rows.sum(key), 6)
                self.assertEqual(rows.avg(key), 2)
                self.assertEqual(rows.min(key), 0)
                self.assertEqual(rows.max(key), 4)
                single = Collection([{key: 9}])
                for method in ("sum", "avg", "min", "max"):
                    self.assertEqual(getattr(single, method)(key), 9)
                    self.assertEqual(getattr(Collection([{}]), method)(key), 0)
                self.assertIsNone(Collection([{key: None}]).min(key))
        rows = Collection([{"a": {"b": 8}}, {"a.b": 1}])
        self.assertEqual(rows.sum("a.b"), 1)
        self.assertEqual(Collection([SimpleNamespace(items=5)]).sum("items"), 5)

    def testPluckRetainsNestedWildcardAndSequenceLookups(self) -> None:
        """
        Resolve paths and indices only where the operation supports them.

        Returns
        -------
        None
            Preserve nested reads and omit missing sequence indices.
        """
        rows = Collection([{"a": [{"b": 1}, {"b": 2}]}, {}])
        self.assertEqual(rows.pluck("a.0.b").all(), [1])
        self.assertEqual(rows.pluck("a.*.b").all(), [[1, 2]])
        self.assertEqual(rows.sum("a.0.b"), 0)
        pairs = Collection([(3, 4), [5, 6], []])
        self.assertEqual(pairs.pluck("1").all(), [4, 6])
        self.assertEqual(pairs.pluck("2").all(), [])

    def testHashIgnoresDictionaryOrderAndAcceptsGroupValues(self) -> None:
        """
        Keep equal mappings interchangeable as dictionary keys and set entries.

        Returns
        -------
        None
            Include nested lists and retain list-backed hash restrictions.
        """
        pairs = [("x", [1]), ("y", 2), ("z", {"item": 3})]
        original = Collection(dict(pairs))
        lookup = {original: "payload"}
        for order in permutations(pairs):
            other = Collection(dict(order))
            self.assertEqual(original, other)
            self.assertEqual(hash(original), hash(other))
            self.assertEqual(lookup[other], "payload")
            self.assertEqual(len({original, other}), 1)
        self.assertNotEqual(original, Collection({"x": 1, "y": 2, "z": 3}))
        with self.assertRaises(TypeError):
            hash(Collection([[]]))

    def testGroupedWindowsPreserveKeysAndValues(self) -> None:
        """
        Apply positional reads to ordered keys and retain each selected group.

        Returns
        -------
        None
            Check text and integer keys, reverse slices and callback behavior.
        """
        for first, last in (("alpha", "beta"), (-1, 0)):
            with self.subTest(first=first, last=last):
                a, b = {"g": first}, {"g": last}
                grouped = Collection([b, a]).groupBy("g")
                self.assertEqual(grouped.first(), first)
                self.assertEqual(grouped.last(), last)
                self.assertEqual(grouped.first(lambda key, end=last: key == end), last)
                self.assertEqual(
                    grouped.last(lambda key, start=first: key == start),
                    first,
                )
                self.assertEqual(grouped.implode(","), f"{first},{last}")
                self.assertEqual(grouped.take(1).all(), {first: [a]})
                self.assertEqual(grouped.take(-1).all(), {last: [b]})
                self.assertEqual(grouped.take(0).all(), {})
                self.assertEqual(grouped.forPage(2, 1).all(), {last: [b]})
                self.assertEqual(grouped.forPage(3, 1).all(), {})
                self.assertEqual(
                    [part.all() for part in grouped.chunk(1)],
                    [{first: [a]}, {last: [b]}],
                )
                self.assertEqual(list(grouped[::-1]), [last, first])
                self.assertEqual(grouped[first], [a])
                self.assertIs(grouped.get(first), grouped.take(1).get(first))
                self.assertEqual(grouped.serialize(), [first, last])
                self.assertEqual(list(grouped), [first, last])
        empty = Collection().groupBy("g")
        self.assertIsNone(empty.first())
        self.assertIsNone(empty.last())
        self.assertEqual(empty.forPage(1, 2).all(), {})
        self.assertEqual(empty.take(-1).all(), {})
        self.assertEqual(empty.implode(","), "")

    def testMappingWindowsFollowPythonSliceRules(self) -> None:
        """
        Retain mapping entries when slicing across arbitrary boundaries.

        Returns
        -------
        None
            Compare stepped and reversed selections with list slicing.
        """
        mapping = {"d": 4, "a": 1, "c": 3, "b": 2}
        rows = Collection(mapping)
        huge = 10**100
        for section in (
            slice(1, 4, 2),
            slice(-1, -4, -2),
            slice(9, 12),
            slice(-9, 2),
            slice(None, None, huge),
            slice(None, None, -huge),
        ):
            with self.subTest(section=section):
                self.assertEqual(
                    list(rows[section].all().items()),
                    list(mapping.items())[section],
                )
        with self.assertRaises(ValueError):
            _ = rows[::0]
        self.assertEqual([chunk.all() for chunk in rows.chunk(huge)], [mapping])
        self.assertEqual(Collection({}).chunk(huge).all(), [])

    def testMembershipPreservesEqualityAcrossHashabilityAndText(self) -> None:
        """
        Match mixed candidate types by equality or by text.

        Returns
        -------
        None
            Verify inclusive and exclusive filters against a linear reference.
        """
        rows = Collection(
            [
                {"id": 1},
                {"id": "1"},
                {"id": bytearray(b"a")},
                {"id": b"b"},
                {"id": [2]},
                {"id": {"a": 1, "b": 2}},
                {},
                {"id": None},
                {"id": 9},
            ],
        )
        candidates = ["1", b"a", bytearray(b"b"), [2], {"b": 2, "a": 1}, None]
        for values in (candidates, [1], [b"a"], [bytearray(b"b")], [], ["None"]):
            with self.subTest(values=values):
                strings = {str(value) for value in values}
                matched, rejected = [], []
                for item in rows:
                    value = item.get("id")
                    target = (
                        matched
                        if value in values or str(value) in strings
                        else rejected
                    )
                    target.append(item)
                self.assertEqual(rows.whereIn("id", values).all(), matched)
                self.assertEqual(
                    rows.whereNotIn("id", Collection(values)).all(),
                    rejected,
                )

    def testMixedCandidatesIndexHashableValues(self) -> None:
        """
        Keep one unhashable candidate from forcing repeated linear scans.

        Returns
        -------
        None
            Bound comparisons for disjoint ranges of hashable integers.
        """
        numbers = [_TrackedInt(i) for i in range(128)]
        candidates = [*numbers, []]
        rows = Collection([{"id": i} for i in range(128, 256)])
        self.assertEqual(rows.whereIn("id", candidates).all(), [])
        self.assertEqual(rows.whereNotIn("id", candidates).all(), rows.all())
        self.assertLessEqual(sum(n.comparisons for n in numbers), len(numbers))

    def testCallbackValidationPrecedesIteration(self) -> None:
        """
        Reject invalid callbacks even when there is nothing to iterate.

        Returns
        -------
        None
            Preserve the documented validation error across all callers.
        """
        for name in (
            "first",
            "last",
            "each",
            "every",
            "filter",
            "map",
            "reject",
            "transform",
        ):
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "callback"),
            ):
                getattr(Collection(), name)(42)

    # ------------------------------------------------ __init__ / all

    def testInitWithNoArguments(self) -> None:
        """Initialize collection with no arguments.

        Validates that a Collection created without items
        contains an empty list.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertEqual(c.all(), [])

    def testInitWithItems(self) -> None:
        """Initialize collection with a list of items.

        Validates that items passed at construction are
        stored and retrievable via all().

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        self.assertEqual(c.all(), [1, 2, 3])

    def testInitWithNoneDefaultsToEmpty(self) -> None:
        """Initialize collection with None defaults to empty.

        Validates that passing None explicitly produces an
        empty collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(None)
        self.assertEqual(c.all(), [])

    # ------------------------------------------------ count / len

    def testCountReturnsItemCount(self) -> None:
        """Return the correct number of items.

        Validates that count returns the number of elements
        stored in the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        self.assertEqual(c.count(), 3)

    def testCountEmptyCollection(self) -> None:
        """Return zero for an empty collection.

        Validates that count returns zero when no items
        are present.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertEqual(c.count(), 0)

    def testLenMatchesCount(self) -> None:
        """Match len with count for consistency.

        Validates that the len dunder returns the same
        value as count.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        self.assertEqual(len(c), c.count())

    # ------------------------------------------------ first / last

    def testFirstReturnsFirstItem(self) -> None:
        """Return the first item from the collection.

        Validates that first returns the element at index 0.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30])
        self.assertEqual(c.first(), 10)

    def testFirstReturnsNoneWhenEmpty(self) -> None:
        """Return None when collection is empty.

        Validates that first returns None for an empty
        collection instead of raising.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertIsNone(c.first())

    def testFirstWithCallback(self) -> None:
        """Return first item matching a callback.

        Validates that first applies the callback filter and
        returns the first matching element.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4])
        result = c.first(lambda x: x > 2)
        self.assertEqual(result, 3)

    def testFirstWithCallbackNoMatch(self) -> None:
        """Return None when no item matches the callback.

        Validates that first returns None when the callback
        rejects all items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        self.assertIsNone(c.first(lambda x: x > 10))

    def testFirstWithCallbackStopsAtFirstMatch(self) -> None:
        """Stop evaluating items after the first callback match.

        Returns
        -------
        None
            No return value.
        """
        visited = []
        result = Collection([1, 2, 3]).first(
            lambda item: visited.append(item) or item == 2,
        )
        self.assertEqual(result, 2)
        self.assertEqual(visited, [1, 2])

    def testLastReturnsLastItem(self) -> None:
        """Return the last item from the collection.

        Validates that last returns the final element.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30])
        self.assertEqual(c.last(), 30)

    def testLastReturnsNoneWhenEmpty(self) -> None:
        """Return None when collection is empty.

        Validates that last returns None for an empty
        collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertIsNone(c.last())

    def testLastWithCallback(self) -> None:
        """Return last item matching a callback.

        Validates that last applies the callback filter and
        returns the last matching element.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4])
        result = c.last(lambda x: x < 4)
        self.assertEqual(result, 3)

    def testLastWithCallbackReturnsLastMatchingNone(self) -> None:
        """Return None when the last matching item is None.

        Returns
        -------
        None
            No return value.
        """
        result = Collection([None, 1, None]).last(lambda item: item is None)
        self.assertIsNone(result)

    # ------------------------------------------------ take

    def testTakePositiveNumber(self) -> None:
        """Take items from the beginning of the collection.

        Validates that a positive number takes from the start.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4, 5])
        result = c.take(3)
        self.assertEqual(result.all(), [1, 2, 3])

    def testTakeNegativeNumber(self) -> None:
        """Take items from the end of the collection.

        Validates that a negative number takes from the end.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4, 5])
        result = c.take(-2)
        self.assertEqual(result.all(), [4, 5])

    def testTakeZeroReturnsEmpty(self) -> None:
        """Return empty collection when taking zero items.

        Validates that taking zero items produces an empty
        collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        result = c.take(0)
        self.assertEqual(result.all(), [])

    # ------------------------------------------------ avg / sum / max / min

    def testAvgOfNumbers(self) -> None:
        """Compute the average of numeric items.

        Validates that avg returns the arithmetic mean of
        all items in the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([2, 4, 6])
        self.assertEqual(c.avg(), 4.0)

    def testAvgOfEmptyCollectionReturnsZero(self) -> None:
        """Return zero for the average of an empty collection.

        Validates that avg returns 0 when no items are present.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertEqual(c.avg(), 0)

    def testAvgWithKey(self) -> None:
        """Compute the average using a dict key.

        Validates that avg extracts values by key and computes
        their arithmetic mean.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([{"v": 10}, {"v": 20}])
        self.assertEqual(c.avg("v"), 15.0)

    def testSumOfNumbers(self) -> None:
        """Compute the sum of numeric items.

        Validates that sum returns the total of all items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        self.assertEqual(c.sum(), 6)

    def testSumOfEmptyCollectionReturnsZero(self) -> None:
        """Return zero for the sum of an empty collection.

        Validates that sum returns 0 when no items exist.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertEqual(c.sum(), 0)

    def testMaxOfNumbers(self) -> None:
        """Return the maximum value from numeric items.

        Validates that max returns the largest element.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([3, 1, 4, 1, 5])
        self.assertEqual(c.max(), 5)

    def testMaxOfEmptyReturnsZero(self) -> None:
        """Return zero for max of an empty collection.

        Validates that max returns 0 when no items exist.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertEqual(c.max(), 0)

    def testMinOfNumbers(self) -> None:
        """Return the minimum value from numeric items.

        Validates that min returns the smallest element.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([3, 1, 4, 1, 5])
        self.assertEqual(c.min(), 1)

    def testMinOfEmptyReturnsZero(self) -> None:
        """Return zero for min of an empty collection.

        Validates that min returns 0 when no items exist.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertEqual(c.min(), 0)

    # ------------------------------------------------ chunk

    def testChunkDividesEvenly(self) -> None:
        """Divide collection into equal-sized chunks.

        Validates that chunk splits items into collections
        of the specified size.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4])
        chunks = c.chunk(2)
        self.assertEqual(chunks.count(), 2)
        self.assertEqual(chunks[0].all(), [1, 2])
        self.assertEqual(chunks[1].all(), [3, 4])

    def testChunkWithRemainder(self) -> None:
        """Handle remainder in the last chunk.

        Validates that the last chunk contains remaining
        items when the total is not evenly divisible.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4, 5])
        chunks = c.chunk(2)
        self.assertEqual(chunks.count(), 3)
        self.assertEqual(chunks[2].all(), [5])

    def testChunkRaisesOnZeroSize(self) -> None:
        """Raise ValueError when chunk size is zero.

        Validates that an invalid chunk size causes
        a ValueError to be raised.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        with self.assertRaises(ValueError):
            c.chunk(0)

    def testChunkRaisesOnNegativeSize(self) -> None:
        """Raise ValueError when chunk size is negative.

        Validates that a negative chunk size causes
        a ValueError to be raised.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        with self.assertRaises(ValueError):
            c.chunk(-1)

    # ------------------------------------------------ collapse

    def testCollapseNestedLists(self) -> None:
        """Flatten nested lists into a single collection.

        Validates that collapse merges sub-lists into one
        flat collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([[1, 2], [3, 4]])
        result = c.collapse()
        self.assertEqual(result.all(), [1, 2, 3, 4])

    # ------------------------------------------------ contains

    def testContainsWithValue(self) -> None:
        """Check if collection contains a specific value.

        Validates that contains returns True when the item
        is present in the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        self.assertTrue(c.contains(2))

    def testContainsMissingValue(self) -> None:
        """Return False when value is not in collection.

        Validates that contains returns False for an absent
        item.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        self.assertFalse(c.contains(99))

    def testContainsWithCallback(self) -> None:
        """Check containment using a callback.

        Validates that a callable key is used to test if
        any item matches the condition.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        self.assertTrue(c.contains(lambda x: x > 2))

    def testContainsWithKeyValue(self) -> None:
        """Check containment with a key-value pair.

        Validates that contains searches for items where
        the specified key matches the given value.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([{"name": "a"}, {"name": "b"}])
        self.assertTrue(c.contains("name", "a"))
        self.assertFalse(c.contains("name", "z"))

    # ------------------------------------------------ diff

    def testDiffRemovesCommonItems(self) -> None:
        """Remove items present in the given list.

        Validates that diff produces a collection without
        elements found in the comparison list.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4])
        result = c.diff([2, 4])
        self.assertEqual(result.all(), [1, 3])

    def testDiffWithCollectionArgument(self) -> None:
        """Accept a Collection as the diff argument.

        Validates that diff works when passed another
        Collection instance.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        other = Collection([2])
        result = c.diff(other)
        self.assertEqual(result.all(), [1, 3])

    # ------------------------------------------------ each

    def testEachAppliesCallback(self) -> None:
        """Apply callback to each item in the collection.

        Validates that each iterates over and transforms
        items using the provided callback.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        c.each(lambda x: x * 2)
        self.assertEqual(c.all(), [2, 4, 6])

    # ------------------------------------------------ every

    def testEveryReturnsTrueWhenAllMatch(self) -> None:
        """Return True when all items satisfy the callback.

        Validates that every returns True if every item
        passes the test.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([2, 4, 6])
        self.assertTrue(c.every(lambda x: x % 2 == 0))

    def testEveryReturnsFalseWhenSomeFail(self) -> None:
        """Return False when some items fail the callback.

        Validates that every returns False if at least one
        item does not pass the test.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([2, 3, 6])
        self.assertFalse(c.every(lambda x: x % 2 == 0))

    # ------------------------------------------------ filter

    def testFilterReturnsMatchingItems(self) -> None:
        """Filter items matching the callback condition.

        Validates that filter produces a collection with
        only items passing the test.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4, 5])
        result = c.filter(lambda x: x > 3)
        self.assertEqual(result.all(), [4, 5])

    def testFilterEmptyResult(self) -> None:
        """Return empty collection when no items match.

        Validates that filter produces an empty collection
        when the callback rejects all items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        result = c.filter(lambda x: x > 10)
        self.assertEqual(result.all(), [])

    def testWhereInSupportsUnhashableValues(self) -> None:
        """Match nested values that cannot be stored in a set.

        Returns
        -------
        None
            No return value.
        """
        collection = Collection([{"value": [1]}, {"value": [2]}])
        self.assertEqual(
            collection.whereIn("value", [[2]]).all(),
            [{"value": [2]}],
        )

    def testWhereNotInSupportsUnhashableValues(self) -> None:
        """Exclude nested values that cannot be stored in a set.

        Returns
        -------
        None
            No return value.
        """
        collection = Collection([{"value": [1]}, {"value": [2]}])
        self.assertEqual(
            collection.whereNotIn("value", [[2]]).all(),
            [{"value": [1]}],
        )

    # ------------------------------------------------ flatten

    def testFlattenNestedStructures(self) -> None:
        """Flatten deeply nested structures.

        Validates that flatten recursively extracts all
        leaf values into a single-dimension collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, [2, [3, 4]], 5])
        result = c.flatten()
        self.assertEqual(result.all(), [1, 2, 3, 4, 5])

    def testFlattenDictValues(self) -> None:
        """Flatten dict values into a flat collection.

        Validates that flatten extracts values from nested
        dicts.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([{"a": 1, "b": 2}])
        result = c.flatten()
        self.assertEqual(result.all(), [1, 2])

    # ------------------------------------------------ forget

    def testForgetRemovesItemByIndex(self) -> None:
        """Remove an item by its index.

        Validates that forget deletes the item at the
        specified index.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30])
        c.forget(1)
        self.assertEqual(c.all(), [10, 30])

    def testForgetMultipleIndices(self) -> None:
        """Remove multiple items by their indices.

        Validates that forget handles multiple keys and
        removes all specified items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30, 40])
        c.forget(0, 2)
        self.assertEqual(c.all(), [20, 40])

    # ------------------------------------------------ forPage

    def testForPageReturnsCorrectSlice(self) -> None:
        """Return the correct page of items.

        Validates that forPage slices the collection for
        the requested page number and size.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4, 5, 6])
        page = c.forPage(2, 2)
        self.assertEqual(page.all(), [3, 4])

    def testForPageFirstPage(self) -> None:
        """Return the first page of items.

        Validates that page 1 starts from the beginning
        of the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4])
        page = c.forPage(1, 2)
        self.assertEqual(page.all(), [1, 2])

    def testForPageRaisesOnZeroPerPage(self) -> None:
        """Raise ValueError when items per page is zero.

        Validates that an invalid page size causes a
        ValueError to be raised.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        with self.assertRaises(ValueError):
            c.forPage(1, 0)

    # ------------------------------------------------ get

    def testGetByIndex(self) -> None:
        """Retrieve an item by index.

        Validates that get returns the item at the given
        index position.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30])
        self.assertEqual(c.get(1), 20)

    def testGetReturnsDefaultWhenMissing(self) -> None:
        """Return default when index is out of range.

        Validates that get returns the default value when
        the index does not exist.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1])
        self.assertEqual(c.get(99, "default"), "default")

    def testGetReturnsNoneByDefault(self) -> None:
        """Return None when index is missing and no default.

        Validates that get returns None when no default
        is specified for a missing index.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1])
        self.assertIsNone(c.get(99))

    # ------------------------------------------------ implode

    def testImplodeStrings(self) -> None:
        """Join string items with a glue string.

        Validates that implode concatenates all items using
        the specified separator.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(["a", "b", "c"])
        self.assertEqual(c.implode("-"), "a-b-c")

    def testImplodeDefaultGlue(self) -> None:
        """Join items with default comma glue.

        Validates that implode uses comma as the default
        separator.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(["x", "y"])
        self.assertEqual(c.implode(), "x,y")

    def testImplodeEmptyCollection(self) -> None:
        """Return empty string for an empty collection.

        Validates that implode returns an empty string when
        the collection has no items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertEqual(c.implode(), "")

    # ------------------------------------------------ isEmpty

    def testIsEmptyReturnsTrueWhenEmpty(self) -> None:
        """Return True for an empty collection.

        Validates that isEmpty correctly identifies a
        collection with no items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertTrue(c.isEmpty())

    def testIsEmptyReturnsFalseWhenNotEmpty(self) -> None:
        """Return False for a non-empty collection.

        Validates that isEmpty returns False when the
        collection contains items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1])
        self.assertFalse(c.isEmpty())

    # ------------------------------------------------ map

    def testMapAppliesCallbackToAll(self) -> None:
        """Apply a callback to all items and return new collection.

        Validates that map produces a new collection with
        each item transformed by the callback.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        result = c.map(lambda x: x * 10)
        self.assertEqual(result.all(), [10, 20, 30])

    # ------------------------------------------------ merge

    def testMergeWithList(self) -> None:
        """Merge a list into the collection.

        Validates that merge appends all items from the
        given list into the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        c.merge([3, 4])
        self.assertEqual(c.all(), [1, 2, 3, 4])

    def testMergeWithCollection(self) -> None:
        """Merge another Collection into the collection.

        Validates that merge accepts a Collection instance
        and appends its items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1])
        c.merge(Collection([2, 3]))
        self.assertEqual(c.all(), [1, 2, 3])

    def testMergeRaisesOnInvalidType(self) -> None:
        """Raise TypeError when merging incompatible types.

        Validates that merge raises TypeError when given
        a value that is not a list or Collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1])
        with self.assertRaises(TypeError):
            c.merge("invalid")

    # ------------------------------------------------ pluck

    def testPluckExtractsValues(self) -> None:
        """Extract values for a given key from all items.

        Validates that pluck collects the specified key
        from each dict item.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([{"n": "a"}, {"n": "b"}, {"n": "c"}])
        result = c.pluck("n")
        self.assertEqual(result.all(), ["a", "b", "c"])

    def testPluckWithKeyIndex(self) -> None:
        """Extract values with a custom key index.

        Validates that pluck uses the specified key as
        dictionary keys in the result.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(
            [
                {"id": 1, "name": "a"},
                {"id": 2, "name": "b"},
            ],
        )
        result = c.pluck("name", "id")
        self.assertEqual(result.all(), {1: "a", 2: "b"})

    # ------------------------------------------------ pop / push / prepend

    def testPopRemovesLastItem(self) -> None:
        """Remove and return the last item.

        Validates that pop extracts the final element and
        reduces the collection size.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        val = c.pop()
        self.assertEqual(val, 3)
        self.assertEqual(c.all(), [1, 2])

    def testPopOnEmptyReturnsNone(self) -> None:
        """Return None when popping from empty collection.

        Validates that pop returns None instead of raising
        when the collection is empty.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertIsNone(c.pop())

    def testPushAddsToEnd(self) -> None:
        """Add an item to the end of the collection.

        Validates that push appends the value at the tail.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        c.push(3)
        self.assertEqual(c.all(), [1, 2, 3])

    def testPrependAddsToBeginning(self) -> None:
        """Add an item to the beginning of the collection.

        Validates that prepend inserts the value at index 0.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([2, 3])
        c.prepend(1)
        self.assertEqual(c.all(), [1, 2, 3])

    # ------------------------------------------------ pull / put

    def testPullRemovesAndReturns(self) -> None:
        """Remove and return an item by key.

        Validates that pull extracts the item at the given
        index and removes it from the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30])
        val = c.pull(1)
        self.assertEqual(val, 20)
        self.assertEqual(c.count(), 2)

    def testPutSetsValueAtIndex(self) -> None:
        """Set a value at the specified index.

        Validates that put replaces the existing value at
        the given index.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        c.put(1, 99)
        self.assertEqual(c.all(), [1, 99, 3])

    # ------------------------------------------------ random

    def testRandomReturnsSingleItem(self) -> None:
        """Return a single random item.

        Validates that random without count returns one
        element from the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4, 5])
        result = c.random()
        self.assertIn(result, [1, 2, 3, 4, 5])

    def testRandomWithCount(self) -> None:
        """Return specified number of random items.

        Validates that random with a count returns a
        collection of that many items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4, 5])
        result = c.random(3)
        self.assertEqual(result.count(), 3)

    def testRandomOnEmptyReturnsNone(self) -> None:
        """Return None for random on empty collection.

        Validates that random returns None when there are
        no items to choose from.

        Returns
        -------
        None
            No return value.
        """
        c = Collection()
        self.assertIsNone(c.random())

    def testRandomRaisesOnExcessiveCount(self) -> None:
        """Raise ValueError when count exceeds collection size.

        Validates that requesting more random items than
        available raises a ValueError.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        with self.assertRaises(ValueError):
            c.random(5)

    # ------------------------------------------------ reduce

    def testReduceAccumulatesValues(self) -> None:
        """Reduce collection to a single accumulated value.

        Validates that reduce applies the callback
        cumulatively to produce a single result.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        result = c.reduce(lambda acc, x: acc + x, 0)
        self.assertEqual(result, 6)

    # ------------------------------------------------ reject

    def testRejectRemovesMatchingItems(self) -> None:
        """Reject items that match the callback.

        Validates that reject removes items for which the
        callback returns True.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4])
        c.reject(lambda x: x > 2)
        self.assertEqual(c.all(), [1, 2])

    # ------------------------------------------------ reverse

    def testReverseOrder(self) -> None:
        """Reverse the order of items.

        Validates that reverse flips the item order in
        the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        c.reverse()
        self.assertEqual(c.all(), [3, 2, 1])

    # ------------------------------------------------ shift

    def testShiftRemovesFirstItem(self) -> None:
        """Remove and return the first item.

        Validates that shift extracts the element at
        index 0 from the collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30])
        val = c.shift()
        self.assertEqual(val, 10)
        self.assertEqual(c.all(), [20, 30])

    # ------------------------------------------------ sort

    def testSortOrdersItemsAscending(self) -> None:
        """Sort items in ascending order.

        Validates that sort arranges items from smallest
        to largest.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([3, 1, 2])
        c.sort()
        self.assertEqual(c.all(), [1, 2, 3])

    def testSortByKey(self) -> None:
        """Sort items by a specified dict key.

        Validates that sort arranges dict items by the
        given key in ascending order.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([{"v": 3}, {"v": 1}, {"v": 2}])
        c.sort("v")
        self.assertEqual(
            c.all(),
            [{"v": 1}, {"v": 2}, {"v": 3}],
        )

    # ------------------------------------------------ unique

    def testUniqueRemovesDuplicates(self) -> None:
        """Remove duplicate items from the collection.

        Validates that unique returns only distinct items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 2, 3, 3, 3])
        result = c.unique()
        self.assertEqual(sorted(result.all()), [1, 2, 3])

    def testUniqueByKey(self) -> None:
        """Remove duplicates based on a dict key.

        Validates that unique with a key returns items with
        distinct values for that key.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(
            [
                {"id": 1, "v": "a"},
                {"id": 2, "v": "b"},
                {"id": 1, "v": "c"},
            ],
        )
        result = c.unique("id")
        self.assertEqual(result.count(), 2)

    # ------------------------------------------------ where / whereIn / whereNotIn

    def testWhereFiltersEqual(self) -> None:
        """Filter items by key-value equality.

        Validates that where returns items matching the
        specified key-value condition.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(
            [
                {"status": "active"},
                {"status": "inactive"},
                {"status": "active"},
            ],
        )
        result = c.where("status", "active")
        self.assertEqual(result.count(), 2)

    def testWhereWithOperator(self) -> None:
        """Filter items using a comparison operator.

        Validates that where supports operators like > and
        returns matching items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([{"v": 1}, {"v": 5}, {"v": 10}])
        result = c.where("v", ">", 3)
        self.assertEqual(result.count(), 2)

    def testWhereRaisesWithNoArgs(self) -> None:
        """Raise ValueError when no arguments are provided.

        Validates that where raises when called with only
        the key and no value or operator.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([{"v": 1}])
        with self.assertRaises(ValueError):
            c.where("v")

    def testWhereInFiltersValues(self) -> None:
        """Filter items where key value is in a list.

        Validates that whereIn returns items whose key
        value matches any in the provided list.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(
            [
                {"id": 1},
                {"id": 2},
                {"id": 3},
            ],
        )
        result = c.whereIn("id", [1, 3])
        self.assertEqual(result.count(), 2)

    def testWhereNotInExcludesValues(self) -> None:
        """Exclude items where key value is in a list.

        Validates that whereNotIn returns items whose key
        value does not match any in the provided list.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(
            [
                {"id": 1},
                {"id": 2},
                {"id": 3},
            ],
        )
        result = c.whereNotIn("id", [2])
        self.assertEqual(result.count(), 2)

    # ------------------------------------------------ zip

    def testZipPairsItems(self) -> None:
        """Pair items from two collections by index.

        Validates that zip produces pairs from both
        collections aligned by position.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        result = c.zip([4, 5, 6])
        self.assertEqual(result.all(), [[1, 4], [2, 5], [3, 6]])

    def testZipRaisesOnInvalidType(self) -> None:
        """Raise TypeError when zipping with invalid type.

        Validates that zip raises TypeError when given
        a value that is not a list or Collection.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1])
        with self.assertRaises(TypeError):
            c.zip("invalid")

    # ------------------------------------------------ toJson / serialize

    def testToJsonReturnsString(self) -> None:
        """Return a JSON string representation.

        Validates that toJson produces a valid JSON string
        from the collection items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        result = c.toJson()
        self.assertEqual(result, "[1, 2, 3]")

    def testSerializeReturnsList(self) -> None:
        """Serialize collection items as a list.

        Validates that serialize returns a plain list of
        the collection items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, "a", None])
        result = c.serialize()
        self.assertEqual(result, [1, "a", None])

    # ------------------------------------------------ transform

    def testTransformModifiesInPlace(self) -> None:
        """Transform items in-place using a callback.

        Validates that transform replaces each item with
        the callback result.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        c.transform(lambda x: x * 2)
        self.assertEqual(c.all(), [2, 4, 6])

    # ------------------------------------------------ groupBy

    def testGroupByKey(self) -> None:
        """Group items by a specified key.

        Validates that groupBy produces a dict mapping
        unique key values to their item lists.

        Returns
        -------
        None
            No return value.
        """
        c = Collection(
            [
                {"type": "a", "v": 1},
                {"type": "b", "v": 2},
                {"type": "a", "v": 3},
            ],
        )
        result = c.groupBy("type")
        data = result.all()
        self.assertIn("a", data)
        self.assertIn("b", data)

    # ---------------------------------------- comparison operators

    def testEqualityWithSameItems(self) -> None:
        """Compare equal collections as equal.

        Validates that two collections with identical items
        are considered equal.

        Returns
        -------
        None
            No return value.
        """
        a = Collection([1, 2, 3])
        b = Collection([1, 2, 3])
        self.assertEqual(a, b)

    def testInequalityWithDifferentItems(self) -> None:
        """Compare different collections as not equal.

        Validates that collections with different items
        are not considered equal.

        Returns
        -------
        None
            No return value.
        """
        a = Collection([1, 2])
        b = Collection([3, 4])
        self.assertNotEqual(a, b)

    def testLessThanComparison(self) -> None:
        """Compare collections with less-than operator.

        Validates that the < operator uses list comparison
        semantics on the underlying items.

        Returns
        -------
        None
            No return value.
        """
        a = Collection([1, 2])
        b = Collection([1, 3])
        self.assertTrue(a < b)

    def testGreaterThanComparison(self) -> None:
        """Compare collections with greater-than operator.

        Validates that the > operator uses list comparison
        semantics on the underlying items.

        Returns
        -------
        None
            No return value.
        """
        a = Collection([1, 3])
        b = Collection([1, 2])
        self.assertTrue(a > b)

    # ------------------------------------------------ iteration

    def testIterationYieldsItems(self) -> None:
        """Iterate over all items in the collection.

        Validates that iterating produces each item in
        the expected order.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30])
        result = list(c)
        self.assertEqual(result, [10, 20, 30])

    # ------------------------------------------------ getitem / setitem

    def testGetItemByIndex(self) -> None:
        """Retrieve item using bracket notation.

        Validates that bracket access returns the item
        at the specified index.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([10, 20, 30])
        self.assertEqual(c[1], 20)

    def testGetItemBySlice(self) -> None:
        """Retrieve a slice as a new Collection.

        Validates that slicing returns a new Collection
        with the specified range.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3, 4])
        result = c[1:3]
        self.assertIsInstance(result, Collection)
        self.assertEqual(result.all(), [2, 3])

    def testSetItemByIndex(self) -> None:
        """Set item using bracket notation.

        Validates that bracket assignment replaces the
        value at the given index.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        c[1] = 99
        self.assertEqual(c[1], 99)

    # ------------------------------------------------ hash

    def testHashIsConsistent(self) -> None:
        """Return consistent hash for same items.

        Validates that collections with identical items
        produce the same hash value.

        Returns
        -------
        None
            No return value.
        """
        a = Collection([1, 2, 3])
        b = Collection([1, 2, 3])
        self.assertEqual(hash(a), hash(b))

    # ---------------------------------------- mapInto

    def testMapIntoCreatesInstances(self) -> None:
        """Map items into instances of a class.

        Validates that mapInto produces a collection of
        class instances initialized from the items.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2, 3])
        result = c.mapInto(str)
        self.assertEqual(result.all(), ["1", "2", "3"])

    def testMapIntoRaisesOnNonType(self) -> None:
        """Raise TypeError when cls is not a type.

        Validates that mapInto raises when given a non-type
        argument for the class parameter.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1])
        with self.assertRaises(TypeError):
            c.mapInto("not_a_type")

    # ---------------------------------------- setAppends

    def testSetAppendsStoresAttributes(self) -> None:
        """Store attributes to append to the collection.

        Validates that setAppends saves the attribute names
        for later use in serialization.

        Returns
        -------
        None
            No return value.
        """
        c = Collection([1, 2])
        c.setAppends(["extra"])
        self.assertIn("extra", c.__appends__)


class TestCollectionRuntimeContract(TestCase):
    """Keep the concrete collection compatible with runtime reflection."""

    def testRuntimeAnnotationsAndParameterContracts(self) -> None:
        """Resolve public and protocol annotations and preserve call parameters.

        Returns
        -------
        None
            No return value.
        """
        for owner in (ICollection, Collection):
            for name, method in vars(owner).items():
                if not inspect.isfunction(method):
                    continue
                if name.startswith("_") and not name.endswith("__"):
                    continue
                with self.subTest(owner=owner.__name__, method=name):
                    signature = inspect.signature(method, eval_str=True)
                    self.assertIsNot(
                        signature.return_annotation,
                        inspect.Signature.empty,
                    )
                    if owner is Collection and name in ICollection.__abstractmethods__:
                        contract = inspect.signature(
                            getattr(ICollection, name),
                            eval_str=True,
                        )
                        actual = [
                            (p.name, p.kind, p.default)
                            for p in signature.parameters.values()
                        ]
                        expected = [
                            (p.name, p.kind, p.default)
                            for p in contract.parameters.values()
                        ]
                        self.assertEqual(actual, expected)
