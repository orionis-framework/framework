# Orionis Foundation

Import `Application` from `orionis`. The application is a container with bootstrap settings, a mutable runtime configuration, named paths, and protocol-specific entry points. Most consuming projects configure it in `bootstrap/app.py` and let their HTTP server or console command manage startup.

## Where to start

| Goal | Guide |
| --- | --- |
| Install the distribution or choose a scaffold | [Installation](installation.md) |
| Build a bootstrap and run a headless application | [Getting started](getting-started.md) |
| Check readiness, register lifecycle hooks, or close resources | [Application lifecycle](application-lifecycle.md) |
| Combine configuration sources or change live settings | [Configuration](configuration.md) |
| Resolve directories, compile bootstrap state, or invalidate a snapshot | [Paths and caching](paths-and-caching.md) |
| Run HTTP or console entry points and diagnose startup | [Deployment](deployment-and-reference.md) |
| Look up a signature, property, or contract | [API reference](api-reference.md) |

## Components and prerequisites

- `Application` implements `IApplication` and extends the dependency-injection container. `create()` loads configuration and registers eager services. `boot()` additionally finishes asynchronous eager startup and acquires headless runtime ownership.
- The configuration registry selects a typed entity for each core section and keeps runtime changes separate from the bootstrap snapshot.
- `Directory` provides a typed view of resolved paths. Optional compilation persists bootstrap metadata for reuse when its monitored inputs stay valid.

Orionis requires Python 3.14 or later. Pass the project root explicitly when code can run from another working directory. Use a supported HTTP entry point to start the HTTP kernel and use `aclose()` for the lifecycle acquired by headless `boot()`.

Related manuals [environment](../../../environment/docs/en/README.md) · [container](../../../container/docs/en/README.md) · [HTTP](../../../http/docs/en/README.md) · [console](../../../console/docs/en/README.md).

[Historical documentation audit](documentation-audit.md) · [Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
