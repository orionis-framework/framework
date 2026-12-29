# Validation, errors, and integration

[Manual](README.md) · [Español](../es/validation-and-errors.md)

## Integration with Orionis

For an injected schema parameter, the container awaits `request.data()` and
validates that data against the declared class before calling the controller.
For invalid input, [HTTP](../../../http/docs/en/requests-and-validation.md)
returns structured `422` errors to JSON/AJAX clients; a browser form can receive
a `302` redirect with flashed errors. [Realtime](../../../realtime/docs/en/hubs-and-methods.md)
applies schema rules while binding remote arguments, and
[MCP](../../../mcp/docs/en/servers-and-tools.md) uses validation for typed tool
inputs and structured outputs, including streamed results. Those integrations
own their transport responses; the validator itself never returns an HTTP response.

The HTTP kernel validates a directly returned `Schema` before JSON output,
including mutated and nested instances. The default status is 200. To set a
different status, headers or a background task, import `response` from
`orionis.http` and use [`return response.schema(result, status_code=201)`](../../../http/docs/en/responses.md)
in the controller. The helper preserves the instance and its type. Invalid
output produces a server error (`500`) without applying the requested options.
A return annotation alone does not convert a dictionary. Wrapping the instance
in `JSONResponse` bypasses automatic output validation.

Schema documentation metadata is consumed by JSON Schema/OpenAPI-related compilers without making those concerns part of instance validation.

## Errors and edge cases

- Missing required fields, incompatible values, and structural bounds become `ValidationException` under `Validator`.
- Direct `msgspec.convert` raises `msgspec.ValidationError`, not the grouped Orionis exception.
- Direct construction does not run the full untrusted-payload validation pipeline.
- Existing schema or `msgspec.Struct` instances inside input mappings and collections are revalidated, even without `Coerce()`, without mutating the originals.
- Rule ordering follows field metadata order; failures are accumulated across fields and nested containers.
- `Message` covers type mismatch, not every rule. Put `message=` on the exact constraint/rule being customized.
- `ActiveUrl` performs network resolution; `Unique` performs database I/O; file/image rules require an uploaded-file-like object.
- Conflicting metadata such as two `MinLength` values or mutually exclusive timezone constraints fails at class declaration.

`ValidationException` accepts one `ValidationFailure` or a sequence of failures.
An explicit summary, including an empty string, is preserved. Without one, the
summary uses the first failure and counts all remaining failures, including
several on one field. `failure` is the first entity, `failures` is an immutable
tuple, and `errors[field]` contains dictionaries with `rule` and `message`.

The signature is `ValidationException(failures, message=None)`. With an
empty sequence, `failure` is `None`, `failures` is `()`, `errors` is `{}`
and the default summary is `"The given data was invalid."`. `error()` returns
`{"message": ..., "errors": ...}`. Use the `rule` code, not a parsed summary
or translated message, when branching in a client. A root type error can
use `""` as its path; not every failure names a declared field.

### Wire names versus Python attributes

Validation uses the encoded names and shape of the target class (including
`rename`, tags and `array_like=True`). Existing instances are expanded for
revalidation **including default-valued fields**, even with `omit_defaults`.
In contrast, `toDict()` uses Python field names. It is not necessarily a
valid wire payload for the same schema:

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.constraints import GreaterThan
from orionis.schemas.fields import Field
from orionis.schemas.validator import Schema as Validator


class Stock(Schema, rename="camel"):
    on_hand: Field[int, GreaterThan(0)]


async def check_stock():
    stock = await Validator.validate({"onHand": 3}, Stock)
    assert stock.toDict() == {"on_hand": 3}
    assert (await Validator.validate(stock, Stock)).on_hand == 3


asyncio.run(check_stock())
```

## Performance and concurrency

Rule plans are shared per schema class in a process-local LRU of up to
1,024 entries; evicted plans can be rebuilt. Compilation is serialized and
recursive warming is guarded. Do not retain request data in a rule instance.

Structural metadata and rule traversal plans are compiled at class creation and cached by schema type. Flat inputs without `Coerce()` use native conversion without a coercion traversal. Existing nested instances are prepared for revalidation. Marked fields are first normalized using a bounded, cached traversal plan; the prepared payload is then used for both validation and failure reporting. Detailed field-by-field error inspection is reserved for rejected input.

Schema instances and metadata plans are compact; validation itself retains no global request state. Asynchronous rules preserve the caller's event loop and transaction. Always await `validate`, even for schemas with no I/O rules. Every rule implements `async def enforce`; use native asynchronous I/O there to avoid blocking the loop. Pure checks do not require worker threads.

## Compatibility

Schema classes are `msgspec.Struct` subclasses and can be encoded by supported `msgspec` codecs. Public declarations support Python 3.14 deferred annotations, string annotations, and explicit annotation mappings. Constraint semantics follow Orionis' compiler; application code should import Orionis metadata rather than constructing `msgspec.Meta` directly when it needs consistent messages and documentation.

At a synchronous program's outer boundary use `asyncio.run(main())`; within
a running loop, await validation directly. Cancelling an awaited database
check propagates cancellation rather than producing a field error.

## Rules inside schema collections

Child schema rules run for direct nested fields and for schemas inside lists, dictionary values, tuples, sets and frozensets, including nested collections, optional values and supported collection aliases such as `Sequence` and `Mapping`. These are Orionis checks in addition to msgspec's type conversion and compiled structural constraints; no manual per-element validation is required.

```python
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.rules import Email


class Contact(Schema):
    email: Field[str, Email()]


class Accounts(Schema):
    contacts: list[Contact]
    by_name: dict[str, Contact]
```

Validation rejects an invalid child email as `contacts[0].email` or `by_name['primary'].email`. Direct nesting still reports paths such as `contact.email`. Dictionary keys are represented with Python `repr`, so punctuation inside a key stays part of that key.

If a field or collection item fails conversion, rules still run on its successfully converted siblings, including valid fields of a partially converted child. The incompatible value does not run its own rules. Collection-level constraints are preserved alongside child failures. Cross-field rules receive the child instance, or its successfully converted fields on the error path, rather than the parent collection.

## Validate an order with nested records

This is a standalone program. It declares the input shape, converts an external dictionary, and uses the instance only after validation. `forbid_unknown_fields=True` is a `msgspec.Struct` option forwarded by the Orionis metaclass; unknown fields are not rejected by default without this option. An optional annotation does not create a default: use `= None` if the client may omit the field.

Conversion and structural constraints run before application rules. Failed conversion collects errors and awaits rules on successfully converted sibling fields and collection items. Rules cannot run on a value that did not convert to its declared type. Client logic should not depend on an exact count of failures from several stages at once.

Messages are grouped in `exception.errors`, the full list is in `exception.failures`, and `exception.error()` supplies a serializable body. Return permitted fields and messages to clients; avoid logging passwords or complete payloads. HTTP/container invocation chooses input and awaits `validate`; this program validates explicitly so it can run without a server.

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.constraints import GreaterThan, MinLength
from orionis.schemas.rules import Email
from orionis.schemas.validator import Schema as Validator
from orionis.schemas.exceptions import ValidationException


class Line(Schema):
    sku: Field[str, MinLength(3)]
    quantity: Field[int, GreaterThan(0)]


class Order(Schema, forbid_unknown_fields=True):
    email: Field[str, Email()]
    lines: Field[list[Line], MinLength(1)]
    note: str | None = None


async def main() -> None:
    order = await Validator.validate(
        {
            "email": "ada@example.com",
            "lines": [{"sku": "BK-1", "quantity": 2}],
        },
        Order,
    )
    assert order.lines[0].quantity == 2
    assert order.note is None
    try:
        await Validator.validate(
            {
                "email": "ada@example.com",
                "lines": [{"sku": "BK-1", "quantity": 0}],
            },
            Order,
        )
    except ValidationException as error:
        assert error.failures
        assert error.error()["errors"] == error.errors
    else:
        raise AssertionError("invalid order accepted")


asyncio.run(main())
```

## Evidence and next steps

[validator.py](../../validator.py) · [validation.py](../../exceptions/validation.py) · [rules_executor.py](../../rules_executor.py)

[Return to the module index](README.md).
