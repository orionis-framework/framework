# Orionis introspection

`orionis.introspection` inspects Python objects, describes callable parameters for dependency injection, and discovers application modules. It is a synchronous library that can be used before application startup.

`Reflection` selects a wrapper for a callable, class, instance, or module. `ReflectDependencies` describes parameters and their resolution metadata. `ModuleInspector` enumerates modules, checks source imports, and loads classes or frozen dataclasses for framework discovery.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Inspect classes, instances, and callables | [Reflection](en/reflection.md) | [Reflexión](es/reflection.md) |
| Read dependency metadata and discover modules | [Dependencies and discovery](en/dependencies-and-discovery.md) | [Dependencias y descubrimiento](es/dependencies-and-discovery.md) |
| Find public imports and signatures | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the public entry points, cache and import rules, and runnable examples.
