# ruff: noqa: TC003
# Keep public callback and iterator annotations resolvable during reflection.
"""Provide collection operations over an ordered sequence of values."""

import contextlib
import json
import operator
import secrets
from functools import reduce
from itertools import batched, groupby, islice
from random import SystemRandom
from collections.abc import Callable, Iterable, Iterator
from typing import Any, Self, cast, overload
from dotty_dict import dotty
from orionis.support.types.contracts.collection import ICollection
from orionis.support.types.uniqueness import unique_items

# Map comparison names to their implementations.
_OPERATORS: dict[str, Any] = {
    "<": operator.lt,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
}
"""Map comparison names to their implementations."""

_MISSING: object = object()
"""
Distinguish an absent key or attribute from an explicit None value.
"""


def _membership_index(values: list[object]) -> tuple[set[object], list[object]]:
    """
    Index hashable candidates and retain the rest for equality comparisons.

    Parameters
    ----------
    values : list[object]
        Candidate values supplied to a membership filter.

    Returns
    -------
    tuple[set[object], list[object]]
        Hash table and candidates requiring linear lookup.
    """
    try:
        return set(values), []
    except TypeError:
        indexed: set[object] = set()
        residual = []
        for value in values:
            try:
                indexed.add(value)
            except TypeError:
                residual.append(value)
        return indexed, residual


class Collection[T = Any](ICollection[T]):
    """Provide collection operations over an ordered sequence of values."""

    def __hash__(self: Self) -> int:
        """
        Hash sequence items in order or mapping keys independently of order.

        Returns
        -------
        int
            Hash compatible with equality, even for mappings of mutable values.

        Raises
        ------
        TypeError
            If a list-backed collection contains an unhashable item.

        Notes
        -----
        Keep the collection and its contents unchanged while using it as a
        dictionary key or set member. Mapping values participate in equality
        but need not be hashable.
        """
        if isinstance(self._items, dict):
            return hash(frozenset(self._items))
        return hash(tuple(self._items))

    def __init__(
        self: Self,
        items: list[T] | dict[Any, Any] | None = None,
    ) -> None:
        """
        Initialize a new Collection instance.

        Parameters
        ----------
        items : list[typing.Any] | dict[typing.Any, typing.Any] | None, optional
            Initial items for the collection (default is None).

        Returns
        -------
        None
            This method does not return a value.
        """
        self._items: list[Any] | dict[Any, Any] = items if items is not None else []
        """Initial items for the collection (default is None)."""
        self.__appends__ = []
        """Computed attributes appended when collection items are serialized."""

    def take(
        self: Self,
        number: int,
    ) -> Collection[T]:
        """
        Take a specific number of items from the collection.

        Parameters
        ----------
        number : int
            The number of items to take. If negative, takes from the end.

        Returns
        -------
        collections.abc.Collection
            Selected items, preserving keys and values for mappings.
        """
        # Take items from the end if number is negative, otherwise from the start
        if number < 0:
            return self[number:]
        return self[:number]

    def first(
        self: Self,
        callback: Callable[[T], object] | None = None,
    ) -> T | None:
        """
        Return the first item in the collection, optionally filtered by a callback.

        Parameters
        ----------
        callback : collections.abc.Callable | None, optional
            A function to filter items before returning the first one,
            by default None.

        Returns
        -------
        object
            First matching item or mapping key, or None when absent.
        """
        if callback is None:
            return next(iter(self._items), None)

        self.__checkIsCallable(callback)
        for item in self._items:
            if callback(item):
                return item
        return None

    def last(
        self: Self,
        callback: Callable[[T], object] | None = None,
    ) -> T | None:
        """
        Return the last item in the collection, optionally filtered by a callback.

        Parameters
        ----------
        callback : collections.abc.Callable | None, optional
            Function to filter items before returning the last one, by default None.

        Returns
        -------
        object
            Last matching item or mapping key, or None when absent.
        """
        if callback is None:
            return next(reversed(self._items), None)

        self.__checkIsCallable(callback)
        result = None
        for item in self._items:
            if callback(item):
                result = item
        return result

    def all(self: Self) -> list[T] | dict[Any, Any]:
        """
        Return all items in the collection.

        Returns
        -------
        list[typing.Any] | dict[typing.Any, typing.Any]
            All items contained in the collection.
        """
        return self._items

    def avg(
        self: Self,
        key: str | None = None,
    ) -> float:
        """
        Compute the average of the items.

        Parameters
        ----------
        key : str | None, optional
            The key to use for calculating the average of values.
            If None, use all items.

        Returns
        -------
        float
            The average value of the items. Returns 0 if calculation fails.
        """
        # Initialize result
        result = 0

        # Get values using the key or use all items if key is None
        items = self._items if key is None else self.__getValue(key)

        # Return zero when there are no values to average.
        if not items:
            return 0

        # Calculate average
        with contextlib.suppress(TypeError):
            result = sum(items) / len(items)
        return result

    def max(
        self: Self,
        key: str | None = None,
    ) -> object:
        """
        Return the maximum value from the items.

        Parameters
        ----------
        key : str | None, optional
            The key to use for finding the maximum value. If None, use all items.

        Returns
        -------
        object
            The maximum value found, or 0 if not found or on error.
        """
        # Get values using the key or use all items if key is None
        result = 0
        items = self._items if key is None else self.__getValue(key)
        try:
            return max(items)
        except TypeError, ValueError:
            pass
        return result

    def min(
        self: Self,
        key: str | None = None,
    ) -> object:
        """
        Return the minimum value from the items.

        Parameters
        ----------
        key : str | None, optional
            The key to use for finding the minimum value. If None, use all items.

        Returns
        -------
        object
            The minimum value found, or 0 if not found or on error.
        """
        result = 0
        items = self._items if key is None else self.__getValue(key)
        try:
            return min(items)
        except TypeError, ValueError:
            pass
        return result

    # A method-bound type preserves the concrete chunk within the mutable collection.
    def chunk[C: Collection](  # noqa: PYI019
        self: C,
        size: int,
    ) -> Collection[C]:
        """
        Divide the collection into smaller collections of a specified size.

        Parameters
        ----------
        size : int
            Number of items in each chunk.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing sub-collections (chunks) of the specified size.
        """
        # Validate size parameter
        if size <= 0:
            error_msg = "Chunk size must be greater than 0"
            raise ValueError(error_msg)

        if isinstance(self._items, dict):
            # batched preallocates each tuple, even for a partial final batch.
            limit = min(operator.index(size), len(self._items) or 1)
            items = [
                self.__class__(dict(batch))
                for batch in batched(self._items.items(), limit, strict=False)
            ]
        else:
            items = [self[i : i + size] for i in range(0, len(self._items), size)]
        collection_type = cast("type[Collection[C]]", type(self))
        return collection_type(items)

    def collapse(self: Self) -> Collection[Any]:
        """
        Collapse the collection of arrays into a single, flat collection.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing all items from nested arrays, flattened.
        """
        items = []
        # Flatten all nested arrays into a single list
        for item in self:
            items += self.__getItems(item)
        return self.__class__(items)

    def contains(
        self: Self,
        key: str | Callable[[T], object],
        value: object | None = None,
    ) -> bool:
        """
        Check if the collection contains a given item.

        Parameters
        ----------
        key : str or collections.abc.Callable
            The key to check for, or a callback function.
        value : typing.Any, optional
            The value to match when key is a string, by default None.

        Returns
        -------
        bool
            True if the item is found, False otherwise.
        """
        # If a value is provided, check for the key-value pair using a lambda.
        if value is not None:
            return self.contains(lambda x: self.__dataGet(x, key) == value)

        # Stop at the first item matching the callable.
        if callable(key):
            return any(key(x) for x in self._items)

        # Otherwise, check if key is in the collection.
        return key in cast("Iterable[object]", self)

    def count(self: Self) -> int:
        """
        Return the number of items in the collection.

        Returns
        -------
        int
            The number of items in the collection.
        """
        # Return the length of the internal _items list
        return len(self._items)

    def diff(
        self: Self,
        items: list[Any] | ICollection,
    ) -> Collection[T]:
        """
        Return items not present in the given collection.

        Parameters
        ----------
        items : list[typing.Any] | collections.abc.Collection
            The items to compare against.

        Returns
        -------
        collections.abc.Collection
            A new collection containing items not found in the provided collection.
        """
        # Extract items from Collection if necessary
        items = self.__getItems(items)
        # Use a set for hashable values and a list for unhashable values.
        try:
            items_set = set(items)
            return self.__class__([x for x in self._items if x not in items_set])
        except TypeError:
            return self.__class__([x for x in self._items if x not in items])

    def each(
        self: Self,
        callback: Callable[[T], T],
    ) -> Collection[T]:
        """
        Iterate over items and apply the callback to each.

        Parameters
        ----------
        callback : collections.abc.Callable
            The callback function to apply to each item.

        Returns
        -------
        collections.abc.Collection
            The current collection instance.
        """
        self.__checkIsCallable(callback)
        # Update the stored items using the supplied callback.
        _its = self._items
        for k in range(len(_its)):
            result = callback(_its[k])
            if not result:
                break
            _its[k] = result
        return self

    def every(
        self: Self,
        callback: Callable[[T], object],
    ) -> bool:
        """
        Determine whether all items satisfy the given callback condition.

        Parameters
        ----------
        callback : collections.abc.Callable
            The callback function to test each item.

        Returns
        -------
        bool
            True if all items pass the test, otherwise False.
        """
        self.__checkIsCallable(callback)
        # Use all() to check if every item satisfies the callback condition
        return all(callback(x) for x in self._items)

    def filter(
        self: Self,
        callback: Callable[[T], object],
    ) -> Collection[T]:
        """
        Filter items in the collection using a callback.

        Parameters
        ----------
        callback : collections.abc.Callable
            Function to determine if an item should be included.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing items for which the callback returns True.
        """
        # Ensure the callback is callable before filtering
        self.__checkIsCallable(callback)
        return self.__class__([item for item in self._items if callback(item)])

    def flatten(self: Self) -> Collection[Any]:
        """
        Flatten the collection into a single dimension.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing all items, flattened to a single dimension.
        """

        def _flatten(items: object) -> Iterator[Any]:
            """
            Yield scalar values from nested lists and dictionaries.

            Parameters
            ----------
            items : object
                Value or nested container to flatten.

            Yields
            ------
            typing.Any
                Scalar values in traversal order.
            """
            if isinstance(items, dict):
                for v in items.values():
                    yield from _flatten(v)
            elif isinstance(items, list):
                for i in items:
                    yield from _flatten(i)
            else:
                yield items

        return self.__class__(list(_flatten(self._items)))

    def forget(
        self: Self,
        *keys: int | str,
    ) -> Self:
        """
        Remove items from the collection by their keys.

        Parameters
        ----------
        *keys : typing.Any
            The keys of the items to remove from the collection.

        Returns
        -------
        collections.abc.Collection
            The current collection instance after removal.
        """
        # Sort keys in reverse order to avoid index shifting issues during deletion
        keys = sorted(keys, reverse=True)
        for key in keys:
            del self[key]
        return self

    def forPage(
        self: Self,
        page: int,
        number: int,
    ) -> Collection[T]:
        """
        Slice the collection for pagination.

        Parameters
        ----------
        page : int
            The page number to retrieve.
        number : int
            The number of items per page.

        Returns
        -------
        collections.abc.Collection
            A new collection retaining the page's items or key-value pairs.
        """
        # Validate parameters
        page = max(page, 1)

        # Validate number parameter
        if number <= 0:
            error_msg = "Number of items per page must be greater than 0"
            raise ValueError(error_msg)

        # Calculate start and end indices for the requested page
        start = (page - 1) * number
        return self[start : start + number]

    @overload
    def get(self, key: int | str) -> T | None: ...

    @overload
    def get[D](self, key: int | str, default: Callable[[], D]) -> T | D: ...

    @overload
    def get[D](self, key: int | str, default: D) -> T | D: ...

    def get(
        self: Self,
        key: int | str,
        default: object | None = None,
    ) -> object:
        """
        Retrieve an item from the collection by key.

        Parameters
        ----------
        key : typing.Any
            The key or index to retrieve from the collection.
        default : typing.Any, optional
            The value to return if the key is not found. Defaults to None.

        Returns
        -------
        typing.Any
            The item at the specified key, or the default value if not found.
        """
        try:
            return self[key]
        except IndexError, KeyError:
            pass
        return self.__value(default)

    def implode(
        self: Self,
        glue: str = ",",
        key: str | None = None,
    ) -> str:
        """
        Join all items in the collection into a single string.

        Parameters
        ----------
        glue : str, optional
            String used to join the items. Default is ",".
        key : str | None, optional
            Key to extract from each item before joining. Default is None.

        Returns
        -------
        str
            Joined items or mapping keys, in iteration order.
        """
        # Return empty string if collection is empty
        if not self:
            return ""

        # If items are not strings and a key is provided, pluck the key values
        if key and not isinstance(self.first(), str):
            return glue.join(str(x) for x in self.pluck(key))

        # Otherwise, join string representations of all items
        return glue.join([str(x) for x in self])

    def isEmpty(self: Self) -> bool:
        """
        Check if the collection is empty.

        Returns
        -------
        bool
            True if the collection is empty, otherwise False.
        """
        # Return True if the collection has no items
        return not self

    def map[U](
        self: Self,
        callback: Callable[[T], U],
    ) -> Collection[U]:
        """
        Apply a function to each item in the collection.

        Parameters
        ----------
        callback : collections.abc.Callable
            Function to apply to each item.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing the mapped items.
        """
        # Ensure the callback is callable before mapping
        self.__checkIsCallable(callback)
        collection_type = cast("type[Collection[U]]", type(self))
        return collection_type([callback(x) for x in self._items])

    @overload
    def mapInto[U](
        self,
        cls: type[U],
        method: None = None,
        **kwargs: object,
    ) -> Collection[U | None]: ...

    @overload
    def mapInto(self, cls: type, method: str, **kwargs: object) -> Collection[Any]: ...

    def mapInto(
        self: Self,
        cls: type,
        method: str | None = None,
        **kwargs: object,
    ) -> Collection[Any]:
        """
        Map items into instances of the given class.

        Parameters
        ----------
        cls : type
            The class to map items into.
        method : str | None, optional
            The method to call on the class, by default None.
        **kwargs : typing.Any
            Additional keyword arguments to pass to the constructor or method.

        Returns
        -------
        collections.abc.Collection
            A new collection with the mapped instances.
        """
        # Validate that cls is a type
        if not isinstance(cls, type):
            error_msg = "cls must be a type"
            raise TypeError(error_msg)

        collection_type = cast("type[Collection[Any]]", type(self))
        mapper = getattr(cls, method, None) if method else None
        if method and mapper is None:
            return collection_type([None] * len(self._items))

        results = []
        # Iterate through each item and map into the class or its method
        for item in self:
            try:
                if method:
                    results.append(mapper(item, **kwargs))
                else:
                    results.append(cls(item, **kwargs))
            except TypeError, AttributeError, ValueError:
                results.append(None)
        return collection_type(results)

    def merge(
        self: Self,
        items: list[T] | ICollection[T],
    ) -> Self:
        """
        Merge the collection with the given items.

        Parameters
        ----------
        items : list[typing.Any] | collections.abc.Collection
            The items to merge into the collection.

        Returns
        -------
        collections.abc.Collection
            The current collection instance with merged items.

        Raises
        ------
        TypeError
            If items cannot be merged due to incompatible types.
        """
        # Ensure items is a list or Collection before merging
        if not isinstance(items, (list, ICollection)):
            error_msg = "Unable to merge incompatible types"
            raise TypeError(error_msg)

        items = self.__getItems(items)
        self._items += items
        return self

    def pluck(
        self: Self,
        value: str,
        key: str | None = None,
    ) -> Collection[Any]:
        """
        Extract values for a given key from all items.

        Parameters
        ----------
        value : str
            The key to extract from each item.
        key : str | None, optional
            The key to use as the result key, by default None.

        Returns
        -------
        collections.abc.Collection
            A new collection containing the plucked values.
        """
        # Initialize attributes as dict or list based on presence of key
        if key:
            attributes: dict[Any, Any] = {}
        else:
            attributes: list[Any] = []

        for item in self:
            # Get the value to pluck
            plucked_value = self.__dataGet(item, value)
            if key:
                # Use the key as the dictionary key
                dict_key = self.__dataGet(item, key)
                attributes[dict_key] = plucked_value
            # Add to list
            elif plucked_value is not None:
                attributes.append(plucked_value)

        # Return a new Collection with the plucked values
        return self.__class__(attributes)

    def pop(self: Self) -> T | None:
        """
        Remove and return the last item from the collection.

        Returns
        -------
        typing.Any
            The last item from the collection, or None if empty.
        """
        # Return None if collection is empty
        if not self:
            return None

        # Remove and return the last item in the internal _items list
        return self._items.pop()

    def prepend(
        self: Self,
        value: T,
    ) -> Self:
        """
        Prepend an item to the beginning of the collection.

        Parameters
        ----------
        value : typing.Any
            The value to prepend to the collection.

        Returns
        -------
        collections.abc.Collection
            The current collection instance with the new item prepended.
        """
        # Insert the value at the start of the internal _items list
        self._items.insert(0, value)
        return self

    def pull(
        self: Self,
        key: int | str,
    ) -> T | None:
        """
        Remove and return an item from the collection by key.

        Parameters
        ----------
        key : typing.Any
            The key of the item to remove.

        Returns
        -------
        typing.Any
            The removed item, or None if not found.
        """
        try:
            value = self[key]
        except IndexError, KeyError:
            return None
        del self[key]
        return value

    def push(
        self: Self,
        value: T,
    ) -> Self:
        """
        Add an item to the end of the collection.

        Parameters
        ----------
        value : typing.Any
            The value to add to the collection.

        Returns
        -------
        collections.abc.Collection
            The current collection instance with the new item appended.
        """
        # Append the value to the internal _items list
        self._items.append(value)
        return self

    def put(
        self: Self,
        key: int | str,
        value: T,
    ) -> Self:
        """
        Insert or update an item in the collection at the specified key.

        Parameters
        ----------
        key : typing.Any
            The key or index at which to set the value.
        value : typing.Any
            The value to assign at the specified key.

        Returns
        -------
        collections.abc.Collection
            The current collection instance with the updated item.
        """
        # Set the value at the specified key in the collection
        self[key] = value
        return self

    @overload
    def random(self, count: None = None) -> T | None: ...

    @overload
    def random(self, count: int) -> Collection[T] | None: ...

    def random(
        self: Self,
        count: int | None = None,
    ) -> T | Collection[T] | None:
        """
        Return one or more random items from the collection.

        Parameters
        ----------
        count : int | None, optional
            The number of items to return. If None, returns a single item.

        Returns
        -------
        typing.Any | collections.abc.Collection | None
            A single random item if count is None, a Collection if count is given,
            or None if the collection is empty.

        Raises
        ------
        ValueError
            If count is greater than the number of items in the collection.
        """
        # Get the total number of items in the collection
        collection_count = self.count()
        if collection_count == 0:
            return None

        # Validate count parameter
        if count is not None:
            if count < 0:
                error_msg = "count argument must be non-negative"
                raise ValueError(error_msg)
            if count > collection_count:
                error_msg = "count argument must be inferior to collection length."
                raise ValueError(error_msg)

        # Return random items based on count
        if count is not None:
            # Select 'count' random items and update the collection
            self._items = SystemRandom().sample(self._items, k=count)
            return self

        # Return a single random item
        return secrets.choice(self._items)

    def reduce(
        self: Self,
        callback: Callable,
        initial: object = 0,
    ) -> object:
        """
        Reduce the collection to a single value using a callback.

        Parameters
        ----------
        callback : collections.abc.Callable
            The function to apply cumulatively to the items.
        initial : typing.Any, optional
            The initial value to start the reduction, by default 0.

        Returns
        -------
        typing.Any
            The reduced value after applying the callback.
        """
        # Use functools.reduce to accumulate values in the collection
        return reduce(callback, self, initial)

    def reject(
        self: Self,
        callback: Callable[[T], object],
    ) -> Self:
        """
        Reject items that pass a given truth test.

        Parameters
        ----------
        callback : collections.abc.Callable
            The callback function to test items.

        Returns
        -------
        collections.abc.Collection
            The current collection instance with items not passing the test.
        """
        # Ensure the callback is callable before filtering
        self.__checkIsCallable(callback)
        # Filter items that do NOT satisfy the callback (opposite of filter)
        self._items = [item for item in self._items if not callback(item)]
        return self

    def reverse(self: Self) -> Self:
        """
        Reverse the order of items in the collection.

        Returns
        -------
        collections.abc.Collection
            The current collection instance with items in reversed order.
        """
        # Reverse the current collection in place.
        self._items.reverse()
        return self

    def serialize(self: Self) -> list[Any]:
        """
        Serialize the collection items as a list.

        Returns
        -------
        list of typing.Any
            The serialized items in the collection.
        """

        def _serialize(item: object) -> object:
            """
            Serialize one collection item with its declared appends.

            Parameters
            ----------
            item : object
                Collection item to serialize.

            Returns
            -------
            object
                Serialized representation of the item.
            """
            # Set appends if present for each item
            if self.__appends__:
                set_appends = getattr(item, "set_appends", _MISSING)
                if set_appends is not _MISSING:
                    with contextlib.suppress(AttributeError):
                        set_appends(self.__appends__)
            # Prefer serialize method, then to_dict, else return as is
            serializer = getattr(item, "serialize", _MISSING)
            if serializer is not _MISSING:
                data = serializer()
                getter = getattr(item, "getAttribute", None)
                if self.__appends__ and isinstance(data, dict) and callable(getter):
                    metadata = getattr(type(item), "__meta__", None)
                    hidden = getattr(metadata, "hidden", ())
                    data = {
                        **data,
                        **{
                            key: getter(key)
                            for key in self.__appends__
                            if key not in hidden
                        },
                    }
                return data
            serializer = getattr(item, "to_dict", _MISSING)
            if serializer is not _MISSING:
                return serializer()
            return item

        return list(map(_serialize, self._items))

    def shift(self: Self) -> T | None:
        """
        Remove and return the first item from the collection.

        Returns
        -------
        typing.Any
            The first item from the collection, or None if the collection is empty.
        """
        # Remove and return the first item using pull(0)
        return self.pull(0)

    def sort(
        self: Self,
        key: str | None = None,
    ) -> Self:
        """
        Sort the items in the collection.

        Parameters
        ----------
        key : str | None, optional
            The key to sort by. If None, sort items directly.

        Returns
        -------
        collections.abc.Collection
            The current collection instance with sorted items.
        """
        # Sort by key if provided, otherwise sort items directly
        if key:
            # Sort by extracting the key from each item
            self._items.sort(key=lambda x: self.__dataGet(x, key))
        else:
            # Sort items directly
            self._items.sort()
        return self

    def sum(
        self: Self,
        key: str | None = None,
    ) -> float:
        """
        Compute the sum of the given values.

        Parameters
        ----------
        key : str | None, optional
            The key to sum by. If None, sum all items.

        Returns
        -------
        float
            The sum of the values. Returns 0 if calculation fails.
        """
        result = 0
        # Get values using the key or use all items if key is None
        items = self._items if key is None else self.__getValue(key)
        with contextlib.suppress(TypeError):
            result = sum(items)
        return result

    def toJson(
        self: Self,
        **kwargs: object,
    ) -> str:
        """
        Return the collection items as a JSON string.

        Parameters
        ----------
        **kwargs : object
            Additional keyword arguments for json.dumps.

        Returns
        -------
        str
            JSON string representing the serialized collection items.
        """
        # Serialize the collection and convert to JSON string
        return json.dumps(self.serialize(), **kwargs)

    def groupBy(
        self: Self,
        key: str,
    ) -> Collection[Any]:
        """
        Group items in the collection by a specified key.

        Parameters
        ----------
        key : str
            The key to group items by.

        Returns
        -------
        collections.abc.Collection
            A new Collection instance containing a dictionary where each key is a
            unique value from the specified key, and each value is a list of items
            sharing that key.
        """
        # Pair each item with its grouping key before sorting.
        keyed = [(self.__dataGet(x, key), x) for x in self._items]
        keyed.sort(key=lambda t: t[0])

        new_dict: dict[Any, list[Any]] = {}
        for k, g in groupby(keyed, key=lambda t: t[0]):
            new_dict[k] = [t[1] for t in g]

        return Collection(new_dict)

    def transform(
        self: Self,
        callback: Callable[[T], T],
    ) -> Collection[T]:
        """
        Transform each item in the collection using a callback.

        Parameters
        ----------
        callback : collections.abc.Callable
            The callback function to transform items.

        Returns
        -------
        collections.abc.Collection
            The current collection instance with transformed items.
        """
        # Ensure the callback is callable before transforming items
        self.__checkIsCallable(callback)
        self._items = [callback(item) for item in self._items]
        return self

    def unique(
        self: Self,
        key: str | Callable[[T], object] | None = None,
    ) -> Collection[T]:
        """
        Return unique items from the collection.

        Parameters
        ----------
        key : str | collections.abc.Callable | None, optional
            Field name or identity selector. Hashable selector results avoid
            quadratic comparisons for arbitrary user-defined objects. Without
            a key, built-in value trees also use equality-compatible indexing.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing only unique items.
        """
        # If no key is provided, use set to get unique items directly
        if not key:
            return self._getUniqueItemsWithoutKey()

        # If the collection is a dict, return as is (no uniqueness logic)
        if isinstance(self.all(), dict):
            return self

        # Otherwise, get unique items based on the specified key
        return self._getUniqueItemsByKey(key)

    def _getUniqueItemsWithoutKey(self: Self) -> Collection[T]:
        """
        Return unique items from the collection without using a key.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing only unique items.
        """
        try:
            # Attempt to use set for hashable items
            items = list(set(self._items))
        except TypeError:
            items = unique_items(list(self._items), lambda item: item)
        return self.__class__(items)

    def _getUniqueItemsByKey(
        self: Self,
        key: str | Callable[[T], object],
    ) -> Collection[T]:
        """
        Get unique items from the collection based on a specified key.

        Parameters
        ----------
        key : str | collections.abc.Callable
            Field name or identity selector used for each item.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing only unique items by the given key.
        """
        selector = key if callable(key) else lambda item: self.__dataGet(item, key)
        return self.__class__(unique_items(list(self), selector))

    def where(
        self: Self,
        key: str,
        *args: object,
    ) -> Collection[T]:
        """
        Filter items by a given key-value pair or comparison.

        Parameters
        ----------
        key : str
            The key to filter by.
        *args : typing.Any
            The operator and value, or just the value.

        Returns
        -------
        collections.abc.Collection
            A new Collection instance containing filtered items.
        """
        # Validate arguments
        if not args:
            error_msg = "At least one argument (value) must be provided"
            raise ValueError(error_msg)

        op: str = "=="
        value: Any = args[0]
        min_args_for_operator = 2

        # If an operator is provided, use it and the next argument as value
        if len(args) >= min_args_for_operator:
            op = args[0]
            value = args[1]

        attributes: list[Any] = []

        # Iterate and filter items based on the key and comparison using __dataGet
        for item in self._items:
            comparison = self.__dataGet(item, key)
            try:
                if self.__makeComparison(comparison, value, op):
                    attributes.append(item)
            except TypeError, ValueError:
                # Skip items that can't be compared
                continue

        return self.__class__(attributes)

    def whereIn(
        self: Self,
        key: str,
        values: list[Any] | ICollection,
    ) -> Collection[T]:
        """
        Filter items where a given key's value is in a list of values.

        Parameters
        ----------
        key : str
            The key to filter by.
        values : list[typing.Any] | collections.abc.Collection
            The list of values to check against.

        Returns
        -------
        collections.abc.Collection
            Items matching a candidate by equality or string representation.
        """
        return self.__filterMembership(key, values, include=True)

    def whereNotIn(
        self: Self,
        key: str,
        values: list[Any] | ICollection,
    ) -> Collection[T]:
        """
        Filter items where a given key's value is not in a list of values.

        Parameters
        ----------
        key : str
            The key to filter by.
        values : list[typing.Any] | collections.abc.Collection
            The list of values to check against.

        Returns
        -------
        collections.abc.Collection
            Items matching no candidate by equality or string representation.
        """
        return self.__filterMembership(key, values, include=False)

    def __filterMembership(
        self,
        key: str,
        values: list[Any] | ICollection,
        *,
        include: bool,
    ) -> Collection[T]:
        """
        Select items by native equality or matching string representations.

        Parameters
        ----------
        key : str
            Field to read from each item.
        values : list or orionis.support.types.contracts.collection.ICollection
            Candidates to index once for the entire filter.
        include : bool
            Keep matches when true, otherwise keep only nonmatches.

        Returns
        -------
        orionis.support.types.Collection
            Selected items in their original order.
        """
        candidates = values.all() if isinstance(values, ICollection) else values
        if isinstance(candidates, dict):
            candidates = list(candidates)
        indexed, residual = _membership_index(candidates)
        strings = {str(value) for value in candidates}
        selected = []
        read = self.__dataGet
        for item in self._items:
            comparison = read(item, key)
            try:
                matched = comparison in indexed
            except TypeError:
                # An unhashable field can compare equal to an indexed candidate.
                matched = comparison in candidates
            else:
                matched = matched or comparison in residual
            if (matched or str(comparison) in strings) is include:
                selected.append(item)
        return self.__class__(selected)

    def zip[U](
        self: Self,
        items: list[U] | ICollection[U],
    ) -> Collection[list[T | U]]:
        """
        Zip the collection with the given items by index.

        Parameters
        ----------
        items : list[typing.Any] | collections.abc.Collection
            The items to zip with.

        Returns
        -------
        collections.abc.Collection
            A new Collection containing pairs of items from both collections.

        Raises
        ------
        TypeError
            If the 'items' parameter is not a list or Collection.
        """
        # Validate input type first
        if not isinstance(items, (list, ICollection)):
            error_msg = "The 'items' parameter must be a list or a Collection"
            raise TypeError(error_msg)

        # Extract items from Collection if necessary
        items = self.__getItems(items)

        # Pair collection items with the supplied values.
        collection_type = cast("type[Collection[list[T | U]]]", type(self))
        return collection_type(
            [[x, y] for x, y in zip(self._items, items, strict=False)],
        )

    def setAppends(
        self: Self,
        appends: list[str],
    ) -> Self:
        """
        Set the attributes to append to the Collection.

        Parameters
        ----------
        appends : list[str]
            The attributes to append.

        Returns
        -------
        collections.abc.Collection
            The current collection instance.
        """
        # Extend the __appends__ list with the provided attributes
        self.__appends__ += appends
        return self

    def addRelation(
        self: Self,
        relation_data: dict[str, Any],
    ) -> Self:
        """
        Add relation data to the collection.

        Parameters
        ----------
        relation_data : dict[str, typing.Any]
            The relation data to add.

        Returns
        -------
        collections.abc.Collection
            The current collection instance.
        """
        # Add relation data to items if they support it
        for item in self:
            set_relation = getattr(item, "setRelation", _MISSING)
            if set_relation is not _MISSING:
                setter = cast("Callable[[str, Any], object]", set_relation)
                for key, value in relation_data.items():
                    setter(key, value)
        return self

    def __getValue(
        self: Self,
        key: str | Callable,
    ) -> list[Any]:
        """
        Read aggregate values by literal dictionary key, attribute or callback.

        Parameters
        ----------
        key : str | collections.abc.Callable
            The key to extract or callback to apply.

        Returns
        -------
        list[typing.Any]
            Selected values in order, skipping absent keys and attributes.
        """
        items: list[Any] = []
        for item in self._items:
            if isinstance(key, str):
                value = (
                    dict.get(item, key, _MISSING)
                    if isinstance(item, dict)
                    else getattr(item, key, _MISSING)
                )
                if value is not _MISSING:
                    items.append(value)
            elif callable(key):
                result = key(item)
                if result:
                    items.append(result)
        return items

    @staticmethod
    def __dataGet(item: object, key: str) -> object:
        """
        Retrieve a value from an item using nested key notation.

        Parameters
        ----------
        item : object
            The item to extract data from.
        key : str
            The key to look for, supporting nested notation.

        Returns
        -------
        object
            The extracted value if found, otherwise None.
        """
        try:
            if isinstance(item, (list, tuple)):
                return item[int(key)] if key.isdigit() else None
            if isinstance(item, dict):
                if "." not in key and "*" not in key:
                    return item.get(key)
                return dotty(item).get(key.replace("*", ":"))
            return getattr(item, key, None)
        except IndexError, AttributeError, KeyError, TypeError, ValueError:
            return None

    def __value(
        self: Self,
        value: object,
    ) -> object:
        """
        Return the evaluated value if callable, otherwise return the value itself.

        Parameters
        ----------
        value : typing.Any
            The value or callable to evaluate.

        Returns
        -------
        typing.Any
            The result of calling the value if it is callable, otherwise the value
            itself.
        """
        # Evaluate the value if it is callable, otherwise return as is
        if callable(value):
            return cast("Callable[[], object]", value)()
        return value

    @staticmethod
    def __checkIsCallable(callback: object) -> None:
        """
        Require a callable before processing collection items.

        Parameters
        ----------
        callback : object
            Candidate callback to check.

        Returns
        -------
        None
            Allow valid callbacks to proceed.

        Raises
        ------
        ValueError
            If the callback is not callable.
        """
        if not callable(callback):
            error_msg = "The 'callback' should be a function"
            raise ValueError(error_msg)  # noqa: TRY004 - Preserve the callback contract.

    def __makeComparison(
        self: Self,
        a: object,
        b: object,
        op: str,
    ) -> bool:
        """
        Compare two values using the specified operator.

        Parameters
        ----------
        a : typing.Any
            The first value to compare.
        b : typing.Any
            The second value to compare.
        op : str
            The comparison operator as a string.

        Returns
        -------
        bool
            True if the comparison is valid, otherwise False.
        """
        # Select the comparison implementation by operator name.
        if op not in _OPERATORS:
            error_msg = "Unsupported operator: " + str(op)
            raise ValueError(error_msg)

        try:
            return _OPERATORS[op](a, b)
        except TypeError:
            # Handle incompatible types by converting to string
            try:
                return _OPERATORS[op](str(a), str(b))
            except TypeError, ValueError:
                return False

    def __iter__(self: Self) -> Iterator[T]:
        """
        Iterate over the items in the collection.

        Yields
        ------
        typing.Any
            Each item in the collection.
        """
        # Yield each item in the internal _items list
        yield from self._items

    def __eq__(
        self: Self,
        other: object,
    ) -> bool:
        """
        Compare the collection with another object for equality.

        Parameters
        ----------
        other : object
            The object to compare with the current collection.

        Returns
        -------
        bool
            True if the collections are equal, False otherwise.
        """
        # Compare items if other is a Collection, else compare directly
        if isinstance(other, Collection):
            return other.all() == self._items
        return other == self._items

    @overload
    def __getitem__(self, item: int | str) -> T: ...

    @overload
    def __getitem__(self, item: slice) -> Self: ...

    def __getitem__(
        self: Self,
        item: int | str | slice,
    ) -> T | Self:
        """
        Retrieve an item or a slice from the collection.

        Parameters
        ----------
        item : int, str or slice
            Index, dictionary key or positional slice. Slicing a mapping
            retains the selected keys and their values in iteration order.

        Returns
        -------
        typing.Any or collections.abc.Collection
            The item at the given index, or a new Collection for a slice.
        """
        # Return a new Collection if a slice is provided, else return the item.
        if isinstance(item, slice):
            if isinstance(self._items, dict):
                size = len(self._items)
                start, stop, step = item.indices(size)
                stride = min(abs(step), size or 1)
                pairs = self._items.items()
                if step < 0:
                    # Express the same window in offsets from the end.
                    start, stop = size - 1 - start, size - 1 - stop
                    window = islice(reversed(pairs), start, stop, stride)
                else:
                    window = islice(pairs, start, stop, stride)
                return self.__class__(dict(window))
            return self.__class__(self._items[item])
        if isinstance(self._items, dict):
            return self._items[item]
        # A string key on a list raises the list's native TypeError.
        return self._items[cast("int", item)]

    def __setitem__(
        self: Self,
        key: int | str,
        value: T,
    ) -> None:
        """
        Set the value at the specified key in the collection.

        Parameters
        ----------
        key : typing.Any
            The index or key at which to set the value.
        value : typing.Any
            The value to assign at the specified key.

        Returns
        -------
        None
            This method does not return a value.
        """
        # Assign the value to the specified key in the internal _items list
        self._items[key] = value

    def __delitem__(
        self: Self,
        key: int | str,
    ) -> None:
        """
        Delete an item from the collection at the specified key.

        Parameters
        ----------
        key : typing.Any
            The index or key of the item to remove.

        Returns
        -------
        None
            This method does not return a value.
        """
        # Remove the item at the specified key from the internal _items list
        del self._items[key]

    def __ne__(
        self: Self,
        other: object,
    ) -> bool:
        """
        Determine if the collection is not equal to another object.

        Parameters
        ----------
        other : object
            The object to compare with the current collection.

        Returns
        -------
        bool
            True if the collections are not equal, otherwise False.
        """
        # Extract items from the other object if it is a Collection
        other = self.__getItems(other)
        # Return True if the items are not equal, otherwise False
        return other != self._items

    def __len__(self: Self) -> int:
        """
        Return the number of items in the collection.

        Returns
        -------
        int
            The total number of items in the collection.
        """
        # Return the length of the internal _items list
        return len(self._items)

    def __le__(
        self: Self,
        other: object,
    ) -> bool:
        """
        Compare if the current collection is less than or equal to another object.

        Parameters
        ----------
        other : object
            The object to compare with the current collection.

        Returns
        -------
        bool
            True if the current collection is less than or equal to the other object,
            False otherwise.
        """
        # Extract items from the other object if it is a Collection
        other = self.__getItems(other)
        # Return True if the items are less than or equal, False otherwise
        return self._items <= other

    def __lt__(
        self: Self,
        other: object,
    ) -> bool:
        """
        Compare if the current collection is less than another object.

        Parameters
        ----------
        other : object
            Object to compare with the current collection.

        Returns
        -------
        bool
            True if the current collection is less than the other object,
            otherwise False.
        """
        # Extract items from the other object if it is a Collection
        other = self.__getItems(other)
        # Return True if the items are less than, otherwise False
        return self._items < other

    def __ge__(
        self: Self,
        other: object,
    ) -> bool:
        """
        Compare if the current collection is greater than or equal to another object.

        Parameters
        ----------
        other : object
            Object to compare with the current collection.

        Returns
        -------
        bool
            True if the current collection is greater than or equal to the other
            object, otherwise False.
        """
        # Extract items from the other object if it is a Collection
        other = self.__getItems(other)
        # Return True if the items are greater than or equal, otherwise False
        return self._items >= other

    def __gt__(
        self: Self,
        other: object,
    ) -> bool:
        """
        Compare if the current collection is greater than another object.

        Parameters
        ----------
        other : object
            The object to compare with the current collection.

        Returns
        -------
        bool
            True if the current collection is greater than the other object,
            otherwise False.
        """
        # Extract items from the other object if it is a Collection
        other = self.__getItems(other)
        # Return True if the items are greater than, otherwise False
        return self._items > other

    @classmethod
    def __getItems(
        cls: type[Self],
        items: object,
    ) -> list[Any] | object:
        """
        Extract the underlying items from a Collection or return the input as-is.

        Parameters
        ----------
        items : list[typing.Any] | collections.abc.Collection | object
            The input to extract items from. If a Collection, its items are
            returned; otherwise, the input is returned unchanged.

        Returns
        -------
        list[typing.Any] | object
            The extracted items if ``items`` is a Collection, otherwise the
            original input.
        """
        # If the input is a Collection, extract its items using the all() method
        if isinstance(items, ICollection):
            items = items.all()
        return items
