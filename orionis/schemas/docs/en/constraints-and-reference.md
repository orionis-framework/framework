# Constraints, metadata, and reference

[Manual](README.md) · [Español](../es/constraints-and-reference.md)

## Public API

`from orionis.schemas import Schema` is the only root export. Advanced APIs are intentionally explicit:

- `orionis.schemas.fields`: `Field`, `Choice`, `Nullable`, `AnyOf`, `Constant`, `Alias`, `Static`.
- `orionis.schemas.constraints`: structural constraints plus all bundled rule classes.
- `orionis.schemas.metadata`: `Coerce`, `Title`, `Description`, `Examples`, `ExtraJsonSchema`, `Extra`, `Message` and the marker base `DocumentMetadata`.
- `orionis.schemas.validator.Schema`: static asynchronous `validate(payload, schema)` utility; always await it and alias it as `Validator` to avoid confusing it with the declaration base.
- `orionis.schemas.rule.Rule`: base for custom rules, with an asynchronous `validate(field, value, instance)` method.
- `orionis.schemas.exceptions.ValidationException`: `failures`, first `failure`, grouped `errors`, summary `message`, and serializable `error()`.
- `orionis.schemas.entities.failure.ValidationFailure(field, rule, message)`: frozen failure record; `toDict()` returns those three keys. Import it from the defining module, not `orionis.schemas.entities`.

The `Schema` facade in `orionis.support.facades` manages **database DDL**;
it is neither the declaration base nor the validator. The validation utility
accepts a Python payload and a **schema class**, not a JSON document to parse,
a schema instance as the second argument, or a list of rules.

## Structural constraints

Import these constructors from `orionis.schemas.constraints`. All accept the
additional keyword-only `message=None`. They compile into native metadata;
they are not `Rule` instances with an `enforce()` method.

| Constructor | Failure code | Test |
| --- | --- | --- |
| `GreaterThan(value)` / `GreaterThanOrEqual(value)` | `gt` / `ge` | Exclusive / inclusive lower numeric bound. |
| `LessThan(value)` / `LessThanOrEqual(value)` | `lt` / `le` | Exclusive / inclusive upper numeric bound. |
| `MultipleOf(value)` | `multiple_of` | Divisibility by a positive number. |
| `MinLength(value)` / `MaxLength(value)` | `min_length` / `max_length` | Inclusive nonnegative length bounds on a compatible type. |
| `Pattern(regex)` | `pattern` | Search a string; supply anchors when the whole string must match. |
| `TimezoneAware()` / `TimezoneNaive()` | `tz_aware` / `tz_naive` | Require / forbid timezone information on a supported temporal type. |

Use only one lower and one upper bound. Equal bounds are possible only when
both are inclusive. Duplicate structural markers, inverted ranges, nonpositive
divisors, negative lengths and conflicting timezone markers are declaration
errors (`MetadataConflictError`, a `ValueError` from `orionis.schemas.compiler`),
not user-input failures. Type/metadata compatibility also depends on `msgspec`.
For item or nullable-branch constraints put `Field` on the item or branch;
for executable rules see [their placement requirements](declaring-schemas.md).

## Conversion, documentation and messages

| Marker (`orionis.schemas.metadata`) | Meaning |
| --- | --- |
| `Coerce()` | Opt in to preparation for the annotated type, including descendant values when applied to a collection or schema. Does not coerce dictionary keys. |
| `Message(text)` | Replace a type-mismatch message at this annotation, not missing-field or rule messages. |
| `Title(value)` / `Description(value)` | Supply field documentation strings for schema generation. |
| `Examples(values)` | List of example values for schema generation. |
| `ExtraJsonSchema(data)` | Add properties to generated JSON Schema. A documentation keyword is not an executable predicate. |
| `Extra(data)` | Attach application-specific metadata without adding a payload field. |

For example, `Field[str, MinLength(2, message="Too short"), Message("Text required")]`
uses different messages for `"x"` and `42`. Neither changes the error codes.
JSON Schema generation and validation are separate: custom Python rules are
not automatically enforceable by a client that reads a generated schema.

## Module structure

| Path | Responsibility |
|---|---|
| `schema.py` | `Schema`, PEP 649-aware metaclass, constraint compilation, plan warming. |
| `fields.py` | Readable aliases for standard typing forms. |
| `constraints.py`, `compiler.py` | Structural metadata and conflict-safe `msgspec.Meta` compilation. |
| `rule.py`, `rules/` | Asynchronous rule validation with pure or native I/O predicates. |
| `validator.py`, `rules_executor.py` | Payload conversion and cached nested rule execution. |
| `coercion.py` | Opt-in, copy-on-write normalization before constraints and rules. |
| `failure_collector.py`, `exception_parser.py` | Multi-field conversion failure recovery and messages. |
| `constraint_plan.py` | Separate constraint plans for collecting every applicable conversion failure. |
| `instance_payload.py` | Expand existing instances without omitting defaults or converting native leaves to JSON. |
| `metadata.py`, `meta/` | Coercion, documentation, message, and metadata marker types. |
| `entities/failure.py`, `exceptions/validation.py` | Immutable failure records and grouped exception output. |

## Evidence and next steps

[constraints.py](../../constraints.py) · [metadata.py](../../metadata.py) · [rule.py](../../rule.py)

[Return to the module index](README.md).
