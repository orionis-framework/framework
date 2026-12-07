# `orionis.cache` documentation

| Guide | Use it to |
| --- | --- |
| [Caching values](caching-values.md) | Design keys and invalidation, perform reads and writes, and share overlapping cache-miss resolutions. |
| [Stores and locks](stores-and-locks.md) | Choose and configure a backend, prepare database storage, and understand lock scope and leases. |
| [Source-derived artifacts](source-artifacts.md) | Save or rebuild a local compiled dictionary and use the rich serializer for trusted data. |
| [API reference](api-reference.md) | Check facade and repository imports, signatures, defaults, and errors. |

Use Python 3.14 or later. Examples using a memory repository can run without
booting the application. The facade needs an initialized Orionis application.
Follow the store guide for filesystem, database, Redis, or Memcached prerequisites.

[Main index](../README.md) · [Español](../es/README.md) · [Agent index (`llms.txt`)](../llms.txt)

[Application lifecycle](../../../foundation/docs/en/README.md) · [ORM](../../../orm/docs/en/README.md)
