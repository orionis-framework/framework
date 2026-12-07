# Logging

Use `Log` or an injected `ILogger` to record events from a booted Orionis application. The singleton `Logger` initializes its configured channel on first use. The default channel is `stack`, a single file without rotation.

| Goal | Guide |
| --- | --- |
| Write messages, inspect configured channels, or use the standard Python logger | [Recording events](writing-logs.md) |
| Configure log paths, severity thresholds, rotation, and retention | [Channels and rotation](rotation-and-lifecycle.md) |
| Size a queue, handle overload, switch channels, or close the logger safely | [Delivery and shutdown](delivery-and-shutdown.md) |
| Look up signatures, public imports, and extension points | [API reference](api-reference.md) |

## Requirements

Orionis requires Python 3.14 or later. The process needs write access to its configured file destinations. Set shared defaults in the application's `logging` section. Use a booted app for the facade and container integration, or construct a standalone logger explicitly and own its shutdown.

Read the [Foundation manual](../../../foundation/docs/en/README.md) for runtime ownership and the [Failure manual](../../../failure/docs/en/README.md) for centralized error reporting.

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
