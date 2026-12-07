# Orionis Foundation

`Application` coordinates an Orionis application's bootstrap, configuration, providers, and runtime resources. It extends the dependency-injection container and exposes ASGI, RSGI, and console entry points. Headless consumers start and close their own application lifecycle.

Foundation's configuration registry loads typed settings, `Directory` exposes resolved paths, and optional bootstrap compilation caches setup data for later starts.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Install and prepare a project | [Installation](en/installation.md) | [Instalación](es/installation.md) |
| Configure and start an application | [Getting started](en/getting-started.md) | [Primeros pasos](es/getting-started.md) |
| Startup readiness, callbacks, and resource ownership | [Application lifecycle](en/application-lifecycle.md) | [Ciclo de vida](es/application-lifecycle.md) |
| Typed settings and runtime changes | [Configuration](en/configuration.md) | [Configuración](es/configuration.md) |
| Resolved paths and compiled snapshots | [Paths and caching](en/paths-and-caching.md) | [Rutas y caché](es/paths-and-caching.md) |
| Runtime entry points and diagnostics | [Deployment](en/deployment-and-reference.md) | [Despliegue](es/deployment-and-reference.md) |
| Interfaces, signatures, and types | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the entry points, runtime rules, and an isolated example.
