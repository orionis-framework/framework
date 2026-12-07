# Logging in Orionis

`orionis.logging` records application events in UTF-8 files. `Logger` wraps the standard Python logger and selects a configured channel. The application provider publishes that service through `ILogger` and the `Log` facade.

A channel selects a file path, severity threshold, and rotation policy. Delivery is synchronous by default. Applications can opt into a bounded background queue for each configured handler.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Record events and inspect channels | [Recording events](en/writing-logs.md) | [Registro de eventos](es/writing-logs.md) |
| Configure files, rotation, and retention | [Channels and rotation](en/rotation-and-lifecycle.md) | [Canales y rotación](es/rotation-and-lifecycle.md) |
| Choose a delivery mode and drain on shutdown | [Delivery and shutdown](en/delivery-and-shutdown.md) | [Entrega y cierre](es/delivery-and-shutdown.md) |
| Find a public import, signature, or error | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the public entry points, operational rules, and runnable examples.
