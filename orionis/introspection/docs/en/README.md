# Introspection and discovery

Use the introspection module to inspect Python code during framework startup or in tooling. Its reflection wrappers expose names, members, and signatures. The container uses dependency metadata for invocation, while application startup and console commands can use module discovery.

| Goal | Guide |
| --- | --- |
| Inspect a callable, abstract class, concrete class, or instance | [Reflection](reflection.md) |
| Read dependency metadata, scan source imports, or load discovered classes | [Dependencies and discovery](dependencies-and-discovery.md) |
| Look up an import, method signature, default, or return type | [API reference](api-reference.md) |

## Requirements

Orionis requires Python 3.14 or later. The package needs no application configuration or running container. Introspection calls are synchronous, including calls that describe async functions. Some operations depend on inspectable source, an importable module, or annotations available at runtime. Orionis recognizes `msgspec.Struct` subclasses when recording schema metadata.

Read the [container manual](../../../container/docs/en/README.md) for invocation and service resolution, and the [console manual](../../../console/docs/en/README.md) for command discovery.

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
