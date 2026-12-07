# Schemas and validation

Use `orionis.schemas` to turn untrusted Python data into a typed record, or
return field-level errors when it cannot be accepted. A schema declares the
shape; `msgspec` checks types and structural bounds; Orionis awaits application
rules on compatible values, including fields of nested records.

**Constructing is not validating.** Subclass `Schema` from `orionis.schemas`.
For input, import `Schema as Validator` from `orionis.schemas.validator` and
call `await Validator.validate(payload, MySchema)`. `toDict()` is a
synchronous conversion of existing values, not a validation or JSON encoder.

| Task | Guide |
| --- | --- |
| Declare fields, defaults, nested types or opt-in conversion | [Declaring schemas](en/declaring-schemas.md) |
| Look up public imports, constraint codes or metadata signatures | [Constraints and API reference](en/constraints-and-reference.md) |
| Choose a built-in rule or implement an asynchronous check | [Application rules](en/application-rules.md) |
| Handle grouped errors, revalidate instances or integrate HTTP/RPC | [Validation and errors](en/validation-and-errors.md) |

[English manual](en/README.md) · [Manual en español](README.es.md) · [Agent index](llms.txt)
