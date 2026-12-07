# ORM and queries

[Module overview](../README.md) | [Español](../es/README.md) |
[Agent index](../llms.txt)

1. [Models, attributes, and persistence](models-and-attributes.md): define an entity, protect input, and save changes.
2. [Query, update, and paginate](querying.md): model and table builders, filters, joins, aggregates, pagination, chunks and bulk writes.
3. [Relate and load models](relationships.md): direct relationships, eager loading, and pivot tables.
4. [Events, scopes, and soft deletes](events-and-scopes.md): domain behavior, query policies, and logical deletion.
5. [Factories and testing](factories-and-testing.md): reproducible data, states, sequences, and controlled persistence.
6. [Schema types and constraints](schema-and-type-reference.md): type catalog, modifiers, composite keys, and shared definitions.
7. [API reference](api-reference.md): supported imports, configuration, return types and errors.

The framework requires Python 3.14 or later. The declaration and query
composition examples do not connect to a database. Examples that execute
queries state which tables they need; use an isolated database when trying them.
