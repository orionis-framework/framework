# Schema types and constraints

[ORM index](README.md) | [API reference](api-reference.md) | [Español](../es/schema-and-type-reference.md)

Orionis column types construct `ColumnDefinition` objects. Database
compiles them for the target dialect. These declarations describe storage;
they are not request-validation schemas. See [models](models-and-attributes.md)
and [table creation](../../../database/docs/en/schema.md).

## Choose column types

Import these types from `orionis.orm` or `orionis.orm.schema.types`. Relevant optional arguments are shown in parentheses; values after `=` are defaults.

| Family | Types and options |
|---|---|
| Generic integers | `Integer()`, `BigInteger()`, `SmallInteger()` |
| Booleans | `Boolean(*, create_constraint=False, name=None)` |
| Text | `String(length=255, collation=None)`, `Text(length=None, collation=None)` |
| Unicode | `Unicode(length=None, collation=None)`, `UnicodeText(length=None, collation=None)` |
| Dates | `Date()`, `Time()`, `DateTime(*, timezone=False)` |
| UUID identity | `Uuid(*, as_uuid=True, native_uuid=True)` |
| Binary | `LargeBinary(length=None)` |
| Decimal numbers | `Numeric(precision=None, scale=None, decimal_return_scale=None, *, asdecimal=True)` |
| Floating point | `Float(precision=None, *, asdecimal=False, decimal_return_scale=None)`, `Double(...)` with the same options |
| Enumeration | `Enum(*enums, name=None, create_constraint=False, native_enum=True, length=None, validate_strings=False)` |
| Interval | `Interval(*, native=True, second_precision=None, day_precision=None)` |
| Python objects | `PickleType(protocol=5, pickler=None, impl=None)` |

For example, `Numeric(12, 2)` specifies decimal precision and scale; avoid
floating point when exact monetary equality is required. `asdecimal` selects
decimal versus floating-point results. Validated lengths are positive
integers or `None`. `Enum` requires at least one value. Native enums and
boolean constraints need backend support. `timezone=True` requests
offset-aware storage where the backend supports it; it does not change
the application timezone.

`PickleType` exists, but unpickling requires trusted data; do not use it for content a third party can modify. Queue serialization does not use this type.

## Explicit SQL types

The `Strict` family names concrete SQL variants. It does not mean strict Python input validation or universal portability.

| Family | Types |
|---|---|
| Integers | `StrictInt()`, `StrictBigInt()`, `StrictSmallInt()` |
| SQL text | `StrictChar`, `StrictVarChar`, `StrictNChar`, `StrictNVarChar`, `StrictClob` |
| SQL binary | `StrictBinary`, `StrictVarBinary`, `StrictBlob` |
| SQL numeric | `StrictReal`, `StrictDoublePrecision`, `StrictDecimal` |
| JSON | `StrictJson(*, none_as_null=False)` |
| Timestamp | `StrictTimestamp(*, timezone=False)` |
| Array | `StrictArray(item_type, *, as_tuple=False, dimensions=None, zero_indexes=False)` |

Text variants accept `length` and `collation`; `StrictVarChar` defaults to
255 while the others default to `None`. Binary variants accept `length=None`.
`StrictReal` and `StrictDoublePrecision` have the same signature as `Float`.
`StrictDecimal(precision=10, scale=2, decimal_return_scale=None, *, asdecimal=True)`
requires positive integer precision and integer scale from zero to precision
(neither accepts booleans); supply both numbers or both `None`.

`StrictArray(Integer())` takes a column declaration, not a Python type.
ARRAY and JSON need compatible backends. `StrictJson(none_as_null=True)`
stores Python `None` as SQL `NULL` instead of JSON `null`.
Public `SchemaType(name=None)`, `NumericCommon()` and `MatchType()` are
auxiliary descriptors rather than ordinary business-column choices.
`ColumnType` identifies the compiler vocabulary.

## Common modifiers

All column types provide `.primary()`, `.nullable()`, `.default(value)`,
`.defaultRaw(sql)`, `.unique()`, `.index()`, `.foreign("table.column")`,
`.autoIncrement()` and `.comment(text)`. These mutate and return the same
definition. Inline models copy their own column declarations when binding
names. A `TableDefinition` is frozen, but its column mapping and definitions
are mutable. Keep shared definitions stable after compilation and create
a new version instead of editing them in place.

`.default(value)` accepts a static value or a zero-argument callable
evaluated on typed inserts, not in the Python model constructor.
`.defaultRaw(sql)` takes a trusted SQL expression without the `DEFAULT`
keyword or bind parameters. The database evaluates it when the column
is omitted. For example, `DateTime().defaultRaw("SYSDATE")` declares
an Oracle server default. A non-string or blank expression raises
`TypeError` or `ValueError`, respectively. The last call to `default`
or `defaultRaw` wins; `hasDefault()` recognizes both, including
`.default(None)`.

`.foreign()` accepts exactly `table.column`; use appropriate structures for schemas or composite keys rather than inventing longer reference strings.

## Define composite keys and shared tables

`TableDefinition(name, columns, primary_key="id", schema=None, comment=None,
composite_primary_key=None, unique_constraints=(), foreign_keys=(), indexes=())`
uses an empty mapping when `columns` is omitted. The mapping keys supply
column names; do not assign names separately. Use `columnNames()` for the
ordered keys and `hasColumn(name)` for membership. Import the definition
and constraints from `orionis.orm.schema`:

```python
from orionis.orm import Integer
from orionis.orm.schema import CompositeForeignKey, TableDefinition, TableIndex

TEAM_MEMBERS_V1 = TableDefinition(
    name="team_members",
    columns={"team_id": Integer(), "member_id": Integer()},
    primary_key="team_id",
    composite_primary_key=("team_id", "member_id"),
    foreign_keys=(
        CompositeForeignKey(("team_id",), "teams", ("id",)),
        CompositeForeignKey(("member_id",), "members", ("id",)),
    ),
    indexes=(TableIndex(("member_id",)),),
)
assert TEAM_MEMBERS_V1.hasColumn("member_id")
```

This example declares structure only. In a booted application, after
creating `teams` and `members` with their `id` keys, use
`await Schema.createFromDefinition(TEAM_MEMBERS_V1)` from a migration
(`Schema` is in `orionis.support.facades`). A model with a single identity
can reference a versioned definition as `table_definition`; the sample
[user model](../../../../app/models/user.py) and
[migration](../../../../database/migrations/m0000000005_create_users_table.py)
share one this way.

`CompositeForeignKey(columns, ref_table, ref_columns, name=None)` relates
ordered tuples; `UniqueConstraint(columns, name=None)` declares uniqueness
and `TableIndex(columns, name=None, unique=False)` declares an index.
`ForeignReference(table, column)` represents a simple reference.

A composite schema PK does not add a complete composite-identity Active Record API: `find`, `save`, and instance operations still use a singular `primary_key`. Use relationships and builders explicitly filtering every key for pivot tables. Constraint declarations also do not imply enforcement on Redshift; check [backend capabilities](../../../database/docs/en/dialects-and-production.md).
