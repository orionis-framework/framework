# Schemas and validation

[Module overview](../README.md) · [Español](../es/README.md) · [Agent index](../llms.txt)

1. [Declare a schema](declaring-schemas.md): field aliases, omission vs. null, structural checks and opt-in coercion.
2. [Look up constraints and metadata](constraints-and-reference.md): public entry points, signatures, error codes and implementation map.
3. [Apply rules](application-rules.md): the 39 bundled rules, custom predicates, file ownership, DNS and SQL checks.
4. [Validate and handle errors](validation-and-errors.md): nested failures, response validation and an executable order example.
5. [Document HTTP models](../../../http/docs/en/openapi.md) using encoded field names and reviewed examples.

Python 3.14+ and `msgspec` are required. Pure validation needs no application
bootstrap or separate schema configuration. Choose I/O rules deliberately:
`Unique` needs a configured SQL connection, `ActiveUrl` resolves a host, and
upload rules may read the caller's file. The examples identify those boundaries.

Related modules: [HTTP](../../../http/docs/en/README.md) · [Database](../../../database/docs/en/README.md) · [Realtime](../../../realtime/docs/en/README.md) · [MCP](../../../mcp/docs/en/README.md).
