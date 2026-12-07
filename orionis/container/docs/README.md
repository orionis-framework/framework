# Service container

`orionis.container` resolves services by class or alias and injects dependencies into constructors, functions, and methods. It supports prebuilt instances and transient, singleton, and scoped bindings.

`Container` owns the binding registry and resolves dependencies from runtime type annotations. A scope holds instances for one unit of work. Orionis `Application` extends the container with provider registration and startup. Facades expose selected services through a class-level interface.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Registration and injection | [Bindings and invocation](en/bindings-and-invocation.md) | [Registro e invocación](es/bindings-and-invocation.md) |
| Application extension | [Providers and facades](en/providers-and-facades.md) | [Proveedores y fachadas](es/providers-and-facades.md) |
| Instance isolation | [Scopes and concurrency](en/scopes-and-concurrency.md) | [Ámbitos y concurrencia](es/scopes-and-concurrency.md) |
| Public signatures | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) summarizes the public entry points and operational rules for coding agents.
