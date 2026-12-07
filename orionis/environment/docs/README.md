# Environment configuration

`orionis.environment` reads typed values from the process environment and manages one selected dotenv file. Use `Env` for environment operations and `env()` for lookup in configuration factories.

Both entry points share the `DotEnv` singleton. It selects a backing file on first use and keeps a file snapshot for `all()`. `EnvironmentCaster` handles explicit types while the facade exposes the synchronous operations to application code.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Lookup, inference, and explicit types | [Typed configuration](en/typed-configuration.md) | [Configuración tipada](es/typed-configuration.md) |
| File selection, precedence, and updates | [Dotenv operations](en/operations-and-reference.md) | [Operaciones con dotenv](es/operations-and-reference.md) |
| Imports, signatures, and exceptions | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the entry points, operational rules, and a runnable example.
