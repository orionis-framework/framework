# Orionis cache

`orionis.cache` stores regenerable application values and local
source-derived artifacts. For values, `CacheManager` selects a store and
reuses its `CacheRepository`. The repository applies key prefixes and
delegates storage and locking to the backend. `FileBasedCache` separately
reads and writes a local compiled dictionary and invalidates it using the
metadata of its monitored files.

Use the `Cache` facade or inject `ICacheManager` in a booted application.
The module supports `memory`, `file`, `redis`, `memcached`, and `database`
stores. Choose a storage scope, key policy, and invalidation strategy that
fit the authoritative data source.

| Topic | English | Español |
| --- | --- | --- |
| Cache values, batches, counters, and resolvers | [Caching values](en/caching-values.md) | [Caché de valores](es/caching-values.md) |
| Configure stores and coordinate concurrent work | [Stores and locks](en/stores-and-locks.md) | [Almacenes y bloqueos](es/stores-and-locks.md) |
| Cache compiled dictionaries and track changes in source files | [Source-derived artifacts](en/source-artifacts.md) | [Artefactos derivados de fuentes](es/source-artifacts.md) |
| Look up imports, signatures, return types, and errors | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[English index](en/README.md) · [Índice en español](README.es.md) · [Agent index (`llms.txt`)](llms.txt)
