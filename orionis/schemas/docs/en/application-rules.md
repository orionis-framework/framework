# Application rules and validation with I/O

[Manual](README.md) · [Español](../es/application-rules.md)

Constraints describe structural bounds compiled at class declaration. A `Rule` checks an application condition after type conversion. Combine them using `Field[T, ...]`; `Field` aliases `typing.Annotated`, not a function accepting `default=`.

The 49 bundled validations comprise 39 executable rules and 10 compiled structural constraints. All executable rules expose the same mandatory asynchronous `enforce` method; structural constraints remain declaration metadata, not a second execution API.

## Choose a bundled rule

| Need | Rules and relevant parameters |
|---|---|
| Empty values | `Empty`, `NoEmpty`. They use the same definition and always return opposite results. |
| Text | `Alpha(ascii_only=False)`, `Ascii`, `Lowercase`, `Uppercase`, `Encoding(encoding="utf-8")`. |
| Prefixes and suffixes | `StartsWith(*prefixes)`, `EndsWith(*suffixes)`, `DoesntStartWith(*prefixes)`, `DoesntEndWith(*suffixes)`. |
| Formats | `Email`, `Json`, `IpAddress(version=4)`, `MacAddress`, `Uuid(version=None)`, `Ulid`. Use `IpAddress(version=None)` to permit IPv4 or IPv6. |
| Size | `Between(minimum, maximum)`, `Size(size)`, `MaxDigits(maximum)`, `DecimalPlaces(minimum, maximum=None)`, `Integer`. |
| Dates | `DateFormat(*formats)`, `After(reference=None)`, `AfterOrEqual`, `Before`, `BeforeOrEqual`. Temporal comparisons share normalization; check the date type declared by your schema. |
| Related fields | `ConfirmPassword(other_field="password")`, `GreaterThanOrEqualField(other_field)`, `LessThanOrEqualField(other_field)`. Put `ConfirmPassword` on the confirmation. |
| Values and secrets | `Accepted`, `Different(*values)`, `StrongPassword`. `Different` compares configured values, not another field. |
| Files | `File`, `Image`, `MimeTypes(*mime_types)`, `Dimensions(...)`. They require a compatible file object; a client-provided path is not an upload. |
| External services | `ActiveUrl`, `Unique(table, column, *, ignore=None, ignore_column="id", connection=None)`. |

Date comparison rules interpret offset-free inputs in the application timezone. A date without a time denotes local midnight. `After`, `Before` and their inclusive variants compare the resulting instants, including both occurrences of a repeated hour when the input specifies an offset.

All accept the keyword option `message=`. `Between` and `Size` measure numeric magnitude, text/collection length, and upload size in kilobytes. `Dimensions` accepts `width`, `height`, `min_width`, `max_width`, `min_height`, `max_height`, `ratio`, `min_ratio`, and `max_ratio`; ratios may be numbers or strings such as `"3/2"`. Image inspection reads headers; it does not convert or sanitize a file. Rules that read upload contents offload the synchronous file reader so disk-backed uploads do not block the event loop.

Cancellation waits for an active synchronous upload read to finish before
propagating `CancelledError`. The reader preserves the caller's ownership of the
upload and does not close it.

Numeric magnitude comparisons preserve `Decimal` precision, including cross-field
bounds. `GreaterThanOrEqualField` and `LessThanOrEqualField` fail validation if
either measurement is a floating-point or decimal `NaN`, even under strict
decimal traps. `MaxDigits` requires an integer or a digit string with an optional sign;
letters and misplaced signs fail. `Integer`, `Email`, `MacAddress`, and `Uuid`
validate the whole format, including rejection of trailing newlines. `Ulid`
requires the ASCII Crockford alphabet and the 128-bit range in either casing.

`Image` and `Dimensions` recognize supported PNG, JPEG, GIF, BMP, and WebP headers
and positive dimensions. They do not decode pixels, validate checksums, or verify
the complete compressed payload. A recognized header alone does not establish
that an image decoder can read the entire file. `Encoding` reports an unreadable
or closed upload as a failed rule.

Temporal comparison rules reject strings that cannot represent a date. Numeric and `None` inputs remain subject to the declared field type. `Dimensions` requires finite ratios, and `Json` rejects text that cannot be encoded as valid UTF-8.

`StrongPassword` requires at least eight characters, an ASCII uppercase letter, an ASCII lowercase letter, and an ASCII digit. It does not require a symbol or check breached passwords. Validation does not replace [hashing](../../../hashing/docs/en/README.md).

## Empty and non-empty values

`Empty()` accepts `None`, empty or whitespace-only strings, numeric zero, `False`, and sized values with length zero. This includes lists, tuples, dictionaries, sets, bytes, arrays and similar containers. Uploaded files are empty when their byte size is zero; checking them never reads file contents. `NoEmpty()` rejects exactly those values.

Whitespace is only inspected, not removed from the stored value. `"0"` and `"false"` are non-empty strings; with `Coerce()`, rules instead see the converted value, so numeric `0` and boolean `False` are empty. Collections are checked by their own length, not their contents: `[None]` and `{"key": None}` are non-empty. Unsized iterators and other objects are considered present without consuming them.

```python
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.rules import Empty, NoEmpty


class Form(Schema):
    name: Field[str, NoEmpty(message="Name required.")]
    tags: Field[list[str], NoEmpty()]
    reserved: Field[str | None, Empty()] = None
```

Both rules accept `message=`. Failures use the codes `empty` and `no_empty`. Missing fields still follow schema requiredness, and type conversion happens before the rules: allowing `None` requires a compatible declared type. The rules are also re-exported by `orionis.schemas.constraints`.

## Match the rule to the field type

A rule is not a type declaration: for example, `Email` skips non-strings.
Use `Field[str, Email()]` if the field must contain text. `Accepted` accepts
`True`, integer `1`, and case-insensitive `"yes"`, `"on"`, `"1"` and `"true"`;
the annotation still determines which values reach the rule. `DecimalPlaces(2)`
requires exactly two decimal places. `DateFormat("YYYY-MM-DD")` uses the
application clock's format tokens, not `strptime` directives. For `After`
and `Before`, `None` means now; a string first checks for a non-`None`
sibling attribute of that name, then is interpreted as a date or relative
keyword (`now`, `today`, `tomorrow`, `yesterday`).

`File()` requires the upload attributes `filename`, `size`, `read` and a
positive integer size. `MimeTypes("image/*")` checks the **declared**
`content_type` without sniffing bytes. `Image()` and `Dimensions()` inspect
headers but request the contents via `read()` without a length: enforce
upload size limits before validation. Upload measurements use 1,024 bytes
per kilobyte. Rules do not take ownership of the file.

## Validation that queries other services

`ActiveUrl` checks hostname DNS resolution, not whether an HTTP resource exists or is safe to download. `await Validator.validate(...)` uses loop-based resolution without blocking the caller's event loop. Apply a resource-access policy independent of format validation.

`Unique` needs a ready Database service. Validation awaits its native I/O and preserves the active connection/transaction. Validation does not guarantee uniqueness against races; also define a database uniqueness constraint and handle persistence conflicts. Never derive `table`, `column`, `ignore_column`, or the connection directly from untrusted input.

`None` skips the uniqueness query. Otherwise the rule tests the column
for equality, optionally excludes the configured row (`ignore_column != ignore`)
and reads at most one match. This is a raw table check, not an ORM model
query with global scopes. SQL errors and cancellation propagate; they are
not evidence of a duplicate value.

## Write a custom rule

Inherit from `Rule`, set `__code__` and `__message__`, and implement `async def enforce(field, value, instance) -> bool`, including for pure predicates. Returning false creates a failure; `instance` allows sibling-field checks. `Rule.validate` always awaits `enforce`; there is no alternate enforcement method or synchronous fallback. Declaring a synchronous override raises `TypeError` when the rule class is created. Use native `await` for I/O, and do not hide blocking I/O inside `enforce`. Short pure checks remain on the caller's thread without worker offloading. Keep rules free from mutable per-request state: schemas and their plans are reused.

```python
from orionis.schemas.rule import Rule


class Even(Rule):
    __code__ = "even"
    __message__ = "Value must be even."

    async def enforce(self, field: str, value: object, instance: object) -> bool:
        return type(value) is int and value % 2 == 0
```

Combine `Even()` with `Field[int, Even()]`. `await rule.validate(field, value,
instance)` returns `None` on success or a `ValidationFailure` on rejection.
Return a boolean from `enforce`, not a replacement value. On the recovery
path `instance` can be a namespace containing only available sibling values;
use `getattr` when a sibling may be missing. Exceptions raised by your rule
are not automatically converted to field failures.

## Combine registration and confirmation

This example checks the original password, its confirmation and explicit
acceptance. It does not persist or authenticate anything. Run it as a script. In an async function, use `await check_registration()` instead of `asyncio.run`.

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.rules import Accepted, ConfirmPassword, Email, StrongPassword
from orionis.schemas.validator import Schema as Validator


class Registration(Schema):
    email: Field[str, Email()]
    password: Field[str, StrongPassword()]
    password_confirmation: Field[str, ConfirmPassword()]
    accepted_terms: Field[bool, Accepted()]


async def check_registration() -> None:
    registration = await Validator.validate(
        {
            "email": "ada@example.com",
            "password": "Example42",
            "password_confirmation": "Example42",
            "accepted_terms": True,
        },
        Registration,
    )
    assert registration.email == "ada@example.com"


asyncio.run(check_registration())
```

Sources: [Rule](../../rule.py) · [Rules](../../rules/__init__.py) · [Validator](../../validator.py).

[Index](README.md).
