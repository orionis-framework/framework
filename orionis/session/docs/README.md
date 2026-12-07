# Orionis HTTP sessions

Keep small browser-specific values on the server across web requests. The
session cookie carries an identifier, not the payload. Flash data survives
one subsequent request; durable application records belong elsewhere.

On a web request, middleware restores a record or binds a new lazy `ISession`.
Handlers read and change it synchronously. When a response is ready, middleware
applies queued flash and navigation tracking; the manager saves through the
configured memory, file, cache or database store and sets the cookie when
needed. Request code does not call `save()`.

| Task | Guide |
| --- | --- |
| Store preferences, repopulate forms or show a notice | [State and flash](en/state-and-flash.md) |
| Choose a driver, prepare SQL storage or handle concurrent requests | [Stores and concurrency](en/stores-and-concurrency.md) |
| Set cookie flags, choose renewal intervals or rotate identifiers | [Configuration and security](en/configuration-and-security.md) |
| Look up public imports, signatures, return values and failure signals | [API reference](en/api-reference.md) |

[English manual](en/README.md) · [Manual en español](README.es.md) · [Agent index](llms.txt)
