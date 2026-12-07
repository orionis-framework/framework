# Hashing configuration and worker capacity

## Configure the application

The stock `config/hashing.py` and Foundation's native `Hashing` entity read these environment variables. The section is available as `app.config("hashing")`. The native entity accepts nested `Argon2` and `Bcrypt` entities or dictionaries and validates both sets of settings at application startup. [Stock configuration](../../../../config/hashing.py) · [Configuration entity](../../../foundation/config/hashing/entities/hashing.py)

| Setting | Environment | Default | Accepted values |
| --- | --- | --- | --- |
| `hashing.driver` | `HASH_DRIVER` | `argon2` | `argon2` or `bcrypt`. The configuration entity also accepts `Drivers` members and normalizes string names. |
| `hashing.argon2.memory` | `ARGON_MEMORY` | 65536 KiB | Integer from 1 through `2**32 - 1`, with at least 8 KiB per lane. |
| `hashing.argon2.threads` | `ARGON_THREADS` | 4 | Integer from 1 through `2**24 - 1`. |
| `hashing.argon2.time` | `ARGON_TIME` | 3 | Integer from 1 through `2**32 - 1`. |
| `hashing.bcrypt.rounds` | `BCRYPT_ROUNDS` | 12 | Integer from 4 through 31. |

Argon2 generates Argon2id hashes. Its memory setting is the total memory cost per call, `threads` is parallelism, and `time` counts passes over memory. bcrypt rounds are the base-two logarithm of its iteration count. Both configurations reject booleans as costs. Configuration entities raise `TypeError` for invalid types and `ValueError` for invalid values. Concrete hasher constructors, applicable per-call overrides, and setters use `HashConfigurationException` for invalid costs.

## Resolve drivers and apply costs

The core provider registers `IHashManager` as a singleton and pins the `Hash` facade during async provider startup. The manager captures its configuration when resolved. Apply changes to the configuration when starting a new application instance and check bootstrap-cache invalidation when compiling configuration. [Provider](../../provider.py) · [Foundation](../../../foundation/docs/en/paths-and-caching.md)

The manager creates each named driver on first resolution and caches it. Pass the canonical name `argon2` or `bcrypt` to `driver()`. Omit the name or pass `None` or an empty string to select the configured default. Each driver loads its native backend on demand and caches the instance for its current costs. Orionis declares `pwdlib[argon2,bcrypt]` as a base dependency. [Manager](../../hash_manager.py) · [Dependency manifest](../../../../pyproject.toml)

- Argon2's `make(..., rounds=...)` overrides its time cost. It also accepts `memory` and `threads` overrides. Applicable overrides build a temporary backend for that call and leave the driver's default costs unchanged. bcrypt uses the `rounds` override and ignores `memory` and `threads`.
- Setters change the shared driver defaults and invalidate its cached backend. Cost snapshots and cache publication use a short lock. Work that already took a snapshot may finish with the previous values. Set shared defaults before handling concurrent requests.
- The configured cost controls new hashes and the comparison performed by `needsRehash()`. Verification uses the costs in the stored hash. Only accept hashes from trusted credential storage, and use the [password workflow](password-storage.md) when upgrading records.

## Plan worker capacity

`make()` and `check()` run blocking work in a dedicated pool, separate from the event loop's default executor. By default, all Argon2 and bcrypt instances in one process share up to two active calls and 14 additional queued calls. This limit applies across event loops. A full pool raises `WorkQueueFullError` from `orionis.support.concurrency` immediately. Handle it as overload at the application boundary. `needsRehash()` is synchronous and inspects the encoded hash and current policy. [Default pool](../../execution.py) · [Bounded executor](../../../support/concurrency.py)

Cancellation can remove queued work before it starts. If native work is already running, cancellation waits for it to finish and the operation retains its admission slot until then. An asyncio timeout therefore cannot guarantee an immediate stop to native work.

The default Argon2 memory cost is 64 MiB per call before backend and process overhead. Actual resource use also depends on the costs encoded in existing hashes, concurrent native calls, parallel lanes per call, and the number of worker processes. The accepted parameter ranges describe backend validation. Measure latency and memory with your actual workload and keep the hashing cost stable when responding to temporary overload.

### Share an executor you own

Pass the same `BoundedExecutor` using `executor=` on both concrete hashers to share a separate budget. The following example uses reduced costs for tests only. The owner closes the executor after its work finishes.

```python
import asyncio

from orionis.hashing import Argon2Hasher, BcryptHasher
from orionis.support.concurrency import BoundedExecutor


async def main() -> None:
    executor = BoundedExecutor(1, max_pending=0, name="test-hash")
    try:
        argon2 = Argon2Hasher(memory=32, threads=1, time=1, executor=executor)
        bcrypt = BcryptHasher(rounds=4, executor=executor)
        candidate = "sample-password"

        argon2_hash = await argon2.make(candidate)
        assert await argon2.check(candidate, argon2_hash)
        bcrypt_hash = await bcrypt.make(candidate)
        assert await bcrypt.check(candidate, bcrypt_hash)
    finally:
        await executor.aclose()


asyncio.run(main())
```

[API reference](api-reference.md) · [Module index](README.md) · [Español](../es/configuration.md)
