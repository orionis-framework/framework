# Transforming collections and strings

[Manual](README.md) · [Español](../es/collections-and-strings.md)

## Quick start

```python
from orionis.support.types import Collection, Stringable

names = Collection(["Ada", "Grace", "Linus"])
long_names = names.filter(lambda name: len(name) > 3).map(str.upper)

assert long_names.all() == ["GRACE", "LINUS"]
assert Stringable("  Orionis framework  ").squish().slug() == "orionis-framework"
```

## Build a summary without changing the original data

`Collection` works in memory. Use Database/ORM queries to filter large datasets before materializing them; chaining `where()` on a collection does not send SQL. `filter`, `map`, `pluck`, `where`, `chunk`, `forPage`, and query operations return another collection. `push`, `put`, `forget`, `merge`, and `transform` mutate the current one. Nested elements may still be the same objects: a new collection is not a deep copy.

This program produces labels for available products. `where("stock", ">", 0)` accepts an explicit operator; `where("active", True)` uses equality. Incomparable values may be omitted by the filter. `groupBy(key)` sorts grouping keys: use mutually comparable values. With hashable elements, `unique()` uses a set and does not promise stable order; choose a transformation with controlled stability when order matters.

`Stringable` is an immutable `str`: transformations return another value. `slug` produces identifier-friendly text but does not check database uniqueness. `toHtmlString()` applies `html.escape` and returns an ordinary `Stringable`. A template engine with autoescaping may escape its entities again; account for that when choosing where escaping occurs. Generic text hashing (`md5`, `sha1`, `sha256`) does not replace the Hashing module's password algorithms.

`pull(key)` removes and returns the item at an index/key, or `None` when
absent. `shift()` takes no key. On a nonempty list-backed collection,
`random()` returns one item; `random(count)` samples without replacement,
changes the collection and returns it. Zero empties it; an empty collection
returns `None` for either call. `mapInto(Target, **kwargs)` passes keyword
arguments alongside each item. Operations accepting `ICollection` also
accept other implementations of that contract.

`sum`, `avg`, `min` and `max` read literal dictionary keys, including
`"items"`, `"values"`, `""` and `"a.b"`. On objects they read attributes.
Missing fields are skipped. Zero and explicit `None` are retained, so
`None` can make a numeric calculation return its fallback of zero.
Use `pluck("a.b")` to traverse a nested path.

`whereIn` accepts a match by equality or by string representation. For
example, the candidate `1` matches both `1` and `"1"`. A missing field
compares as `None`. `whereNotIn` returns the complement in source order.
Both filters index hashable candidates. Many unhashable values can still
require linear scans for each row.

Replacement text passed to `replace()` is literal even for case-insensitive searches. `replaceArray()` consumes matches from the original text in order; inserted values are not searched again. `replaceMatches()` remains the regular-expression API. `stripTags(allowed_tags)` preserves allowed tags and their attributes, removes other tags, and retains their text; a nonempty allowlist also decodes HTML entities. This operation does not sanitize HTML. `encrypt()` and `decrypt()` delegate to the configured Crypt service and return plain strings.

`toDate(format_str="%Y-%m-%d")` returns a standard-library `datetime`.
Omitting the argument uses `strptime` with that date-only format; **pass
`None` explicitly** to parse an ISO timestamp. A supplied offset is
preserved; naive input uses the application timezone. There is no `tz`
argument on `Stringable.toDate`. Invalid text raises `ValueError`.
Formats with a day of the month and no year use 1900. Include a leap year
in the input and format to parse February 29.

`Stringable.split()` and `split(None, limit)` use native whitespace splitting, including empty input and consecutive whitespace. A string pattern keeps regex splitting; a positive integer keeps fixed-length chunks. Chunk mode retains every chunk regardless of `limit`. Invalid chunk sizes and non-integer limits raise explicit errors rather than silently discarding input.

## Pagination and serialization

`Collection(items=None)` retains the supplied list or dictionary. `all()`
returns that actual backing object, not a snapshot. `groupBy(key).all()`
returns a `dict` of keys to lists (empty groups: `{}`). Iterating a grouped
collection iterates its keys, so `serialize()` is not a grouped-dictionary
export. On a list it uses each item's `serialize()` or `to_dict()` when
available, otherwise returns the item unchanged. `toJson(**kwargs)` encodes
that list with `json.dumps`; arbitrary objects need a supported encoder.

For grouped or dictionary-backed collections, `first()`, `last()` and
`implode()` use keys in iteration order. Use `get(key)` to read a group.
Slices, `take`, `forPage` and the parts of `chunk` preserve key-value pairs.

```python
from orionis.support.types import Collection

rows = Collection([{"g": "beta", "items": 4}, {"g": "alpha", "items": 2}])
assert rows.sum("items") == 6
groups = rows.groupBy("g")
assert groups.first() == "alpha"
assert groups.forPage(2, 1).all() == {"beta": [{"g": "beta", "items": 4}]}
```

Keep a collection and its contents unchanged while using it as a dictionary
key or set member. List items must be hashable. Dictionary-backed collections
hash their keys independently of order. Equality still compares values, which
can include lists or other unhashable data.

`unique(key=None)` has two distinct order contracts on lists. Without a key
and with hashable items, do not depend on order. With a field or selector it
keeps the first representative for each comparison value. Unhashable built-in
trees can be indexed on larger inputs; small inputs (up to 128) and unsupported
or cyclic values fall back to equality comparisons. Prefer a hashable business
key rather than relying on a universal complexity bound.

```python
from orionis.support.types import Collection, Stringable

rows = Collection([{"id": 2, "tag": "a"}, {"id": 1, "tag": "b"}, {"id": 2, "tag": "c"}])
assert rows.unique("id").pluck("tag").all() == ["a", "b"]
assert len(rows.groupBy("id").all()[2]) == 2
assert (
    Stringable("2026-01-15T08:30:00+02:00").toDate(None).utcoffset().total_seconds()
    == 7200
)
```

`forPage(page, number)` selects a window of an already loaded collection and does not know a database's persisted total. `chunk(size)` groups elements in memory. `chunk` requires a positive size and `forPage` a positive `number`; page values below 1 are normalized to 1. Use `serialize()` for serializable structures and `toJson(**kwargs)` for JSON; `all()` may expose the current structure. Avoid sharing and mutating the same instance across tasks.

```python
from orionis.support.types import Collection, Stringable

products = Collection(
    [
        {"name": "Desk lamp", "stock": 3, "active": True},
        {"name": "Notebook", "stock": 0, "active": True},
        {"name": "USB cable", "stock": 2, "active": False},
    ]
)
labels = products.where("active", True).where("stock", ">", 0).pluck("name")
slugs = labels.map(lambda name: str(Stringable(name).slug()))
assert slugs.all() == ["desk-lamp"]
assert products.count() == 3
assert Stringable("  Ada   Lovelace  ").squish().value() == "Ada Lovelace"
```

## Evidence and next steps

[collection.py](../../types/collection.py) · [stringable.py](../../types/stringable.py)

[Return to the module index](README.md).
