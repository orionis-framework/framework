# Declaring schemas and converting data

[Manual](README.md) · [Español](../es/declaring-schemas.md)

Run the `Profile` examples in order in the same module. `Validator` aliases
the validation utility, distinct from the declaration base.

Run the `asyncio.run` examples as scripts. In a running event loop, await the example function directly.

## Quick start

```python
from orionis.schemas import Schema
from orionis.schemas.constraints import GreaterThanOrEqual, MaxLength, MinLength
from orionis.schemas.fields import Field


class Profile(Schema):
    name: Field[str, MinLength(2), MaxLength(80)]
    age: Field[int, GreaterThanOrEqual(18)]
    newsletter: bool = False


profile = Profile(name="Ada", age=36)
assert profile.toDict() == {"name": "Ada", "age": 36, "newsletter": False}
```

## Core concepts

### Schema and Field

`Schema` supplies compact typed storage and `toDict()`. `Field` is `typing.Annotated`, not a runtime descriptor: `Field[str, MinLength(2)]` preserves the underlying `str` annotation while attaching metadata. `Choice`, `Nullable`, `AnyOf`, `Constant`, `Alias`, and `Static` are readable aliases for standard typing forms.

| Alias | Equivalent | Purpose |
| --- | --- | --- |
| `Field` | `Annotated` | Attach constraints, rules, and metadata to a field type. |
| `Choice` | `Literal` | Accept only the listed literal values. |
| `Nullable` | `Optional` | Permit `None`; omission still requires a default. |
| `AnyOf` | `Union` | Accept alternative types supported by `msgspec`. |
| `Constant` | `Final` | Express intent to type checkers; it does not validate values or prevent runtime assignment. |
| `Alias` | `TypeAlias` | Declare reusable type aliases. |
| `Static` | `ClassVar` | Declare a class attribute excluded from the payload. |

Use `Choice` for concrete allowed values. Declare `Constant` at module level, not
as a schema field type. `Nullable[T] = None` permits omission. Union conversion
must be supported by `msgspec`: `AnyOf[int, str]` works, while `AnyOf[str, bytes]`
is not a compatible alternative.

Declarations support Python 3.14 deferred annotations, string annotations from
`from __future__ import annotations`, and explicit `__annotations__` mappings.
Referenced names must be available when those annotations are evaluated.

`toDict()` recursively converts nested `Schema` and plain `msgspec.Struct` instances into dictionaries, including instances inside dictionary values, lists, and tuples. Python field names, dictionary keys, and list/tuple types are preserved; other leaf values such as `datetime` and `Decimal` objects remain unchanged. The conversion does not mutate the source instance or its containers.

### Structural constraints

`GreaterThan`, `GreaterThanOrEqual`, `LessThan`, `LessThanOrEqual`, `MultipleOf`, `Pattern`, `MinLength`, `MaxLength`, `TimezoneAware`, and `TimezoneNaive` compile into the low-level conversion descriptor. Conflicting, duplicate, impossible, or invalid combinations fail when the schema class is created.

`Pattern` searches for a match; it does not add anchors. Supply an anchored
expression when the entire input must match. Constraints also apply inside
supported collection and union annotations. For a nullable constrained number,
use `Nullable[Field[int, GreaterThanOrEqual(1)]]`. Executable rules inside a
collection item or union branch are rejected at declaration; use a child schema
with a ruled field, or attach a rule to the outer collection field.

### Opt-in coercion

Fields remain strict unless their annotation includes `Coerce()` from `orionis.schemas.metadata`. The marker infers its target from the declared type and converts input before structural constraints and application rules:

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.constraints import GreaterThan
from orionis.schemas.metadata import Coerce
from orionis.schemas.validator import Schema as Validator


class QuantityInput(Schema):
    quantity: Field[int, Coerce(), GreaterThan(0)]


async def check_quantity() -> None:
    payload = {"quantity": "12"}
    quantity = await Validator.validate(payload, QuantityInput)
    assert quantity.quantity == 12
    assert type(quantity.quantity) is int
    assert payload == {"quantity": "12"}


asyncio.run(check_quantity())
```

`"0"` converts to `0` and fails `GreaterThan(0)`. Incompatible values such as `"abc"`, `""`, `"1.5"`, and `None` remain type errors; they are never truncated or replaced with zero. Conversion follows native non-strict formats, not arbitrary Python constructors: for example, `"0012"` is rejected, and `"false"` converts to `False` for a boolean target.

Use `list[Field[int, Coerce()]]` to mark individual items. A marker on an entire collection or nested schema enables coercion for its descendant values and fields. Dictionary keys and unmarked siblings remain strict. Nullable types keep `None`; missing required fields stay missing. Already compatible union branches retain their type.

Metadata order does not change the phases: coercion precedes type/constraint checks, then application rules run with typed values. The same prepared values are used for complete error reporting, including nested paths and custom messages. Source containers are not mutated.

Coercion runs through `await Validator.validate(...)`, not direct construction or direct `msgspec.convert`. It also applies when that schema is validated as a response; leave output fields unmarked, or use a separate output schema, when outputs must remain strict.

Use [application rules](application-rules.md) for checks that inspect typed
values or sibling fields. Use [metadata](constraints-and-reference.md) to
document fields or customize messages. Neither makes direct construction a
validating operation.

## Examples

### Convert and validate an untrusted mapping

```python
# Requires the Profile class from Quick start.
import asyncio
from orionis.schemas.validator import Schema as Validator


async def check_profile() -> None:
    profile = await Validator.validate(
        {"name": "Grace", "age": 37, "newsletter": True},
        Profile,
    )
    assert isinstance(profile, Profile)
    assert profile.newsletter is True


asyncio.run(check_profile())
```


### Inspect grouped validation failures

```python
# Requires the Profile class from Quick start.
import asyncio
from orionis.schemas.exceptions import ValidationException
from orionis.schemas.validator import Schema as Validator


async def check_invalid_profile() -> None:
    try:
        await Validator.validate({"name": "x", "age": 12}, Profile)
    except ValidationException as exception:
        assert set(exception.errors) == {"name", "age"}
        assert len(exception.failures) == 2
        payload = exception.error()
        assert payload["message"]
    else:
        raise AssertionError("invalid profile was accepted")


asyncio.run(check_invalid_profile())
```


### Await validation in async code

```python
import asyncio
from orionis.schemas.validator import Schema as Validator


async def example() -> None:
    profile = await Validator.validate({"name": "Lin", "age": 21}, Profile)
    assert profile.name == "Lin"


asyncio.run(example())
```


### Use schema parameters with container invocation

In a registered HTTP controller, the container validates request data before
invoking the method. The response below serializes the chosen fields explicitly;
see [input versus response validation](validation-and-errors.md).

```python
from orionis.http import JSONResponse, Response


async def store_profile(payload: Profile) -> Response:
    return JSONResponse({"profile": payload.toDict()}, status_code=201)
```

## Configuration

The schemas package has no global configuration or environment variables. Every constraint and rule is declared on its field. I/O rules carry their own parameters—for example `Unique(table, column, connection=...)`—and consume already configured database/network services.

## Evidence and next steps

[schema.py](../../schema.py) · [compiler.py](../../compiler.py) · [validator.py](../../validator.py) · [fields.py](../../fields.py)

[Return to the module index](README.md).
