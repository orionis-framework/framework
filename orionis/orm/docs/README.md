# ORM and queries

`orionis.orm` provides Active Record models, a fluent SQL query builder,
relationships and test-data factories. Models return typed instances;
`DB.table(...)` uses the same query language but returns dictionaries.

Models map declared columns to attributes, track changes and can add lifecycle
events, query scopes and soft deletes. Relationships can be queried individually
or loaded in batches. Factories build models without a database or save them
through the normal model lifecycle.

A builder assembles a mutable query plan synchronously. Await operations that
read or write data, or use `async for` for chunked reads.
[Database](../../database/docs/en/README.md) resolves connections, compiles plans
for the selected SQL dialect and manages transactions and migrations.
Boot the application before using `DB` or querying models, and create the
tables first: declaring a model or a `TableDefinition` does not run DDL.

## Choose a guide

[English index](en/README.md) | [Índice en español](README.es.md) |
[Agent index (`llms.txt`)](llms.txt)

| Task | Guide |
| --- | --- |
| Declare a model, cast attributes or save a record | [Models, attributes, and persistence](en/models-and-attributes.md) |
| Filter, join, paginate, read in chunks or write in bulk | [Queries](en/querying.md) |
| Define relations or work with a pivot table | [Relationships](en/relationships.md) |
| Share filters or control the lifecycle of a model | [Events, scopes, and soft deletes](en/events-and-scopes.md) |
| Generate test data with states and sequences | [Factories and testing](en/factories-and-testing.md) |
| Choose column types, defaults or constraints | [Schema types and constraints](en/schema-and-type-reference.md) |
| Verify imports, configuration, signatures and exceptions | [API reference](en/api-reference.md) |
