# Password hashing API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Imports

| Public name | Module |
| --- | --- |
| `HashManager`, `Argon2Hasher`, `BcryptHasher` | [`orionis.hashing`](../../__init__.py) |
| `IHasher`, `IHashManager` | [`orionis.hashing.contracts`](../../contracts/__init__.py) |
| `Hash` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `HashProvider` | [`orionis.hashing.provider`](../../provider.py) |
| `HashException`, `HashConfigurationException`, `HashDriverNotSupportedException`, `MissingHashDependencyException` | [`orionis.hashing.exceptions`](../../exceptions.py) |
| `BoundedExecutor`, `WorkQueueFullError` | [`orionis.support.concurrency`](../../../support/concurrency.py) |

The hashing package resolves its concrete exports lazily. `IHasher` describes operations shared by both concrete drivers and the manager. `IHashManager` adds driver selection.

## Shared operations

```text
async make(value: str, *, rounds: int | None = None, memory: int | None = None, threads: int | None = None) -> str
async check(value: str, hashed: str) -> bool
needsRehash(hashed: str) -> bool
getAlgorithm() -> str
setRounds(rounds: int) -> Self
```

| Method | Result and behavior |
| --- | --- |
| `make()` | Computes and returns a salted encoded hash as a string. The optional cost overrides apply to that call. |
| `check()` | Verifies the candidate against the stored encoded hash. Returns `True` for a match and `False` for a mismatch or a rejected hash. |
| `needsRehash()` | Checks the stored format and algorithm parameters against current policy. It returns `True` when the driver considers the hash outdated or rejects it. |
| `getAlgorithm()` | Returns `"argon2id"` or `"bcrypt"` for the corresponding driver. |
| `setRounds()` | Updates the active driver's cost and returns the same instance. |

Verification uses the parameters encoded in the stored hash. A positive `needsRehash()` result is a policy decision. Verify first, then generate and persist any replacement through the application. See [Password storage](password-storage.md).

## HashManager and Hash

```text
HashManager(app: IApplication)
driver(name: Literal["argon2"]) -> Argon2Hasher
driver(name: Literal["bcrypt"]) -> BcryptHasher
driver(name: str | None = None) -> IHasher
getDefaultDriver() -> str
```

`HashManager` reads the application's `hashing` section at construction. A missing section uses the configuration entity's defaults, which can read the environment. It creates and caches drivers on first selection. Use the exact driver name `"argon2"` or `"bcrypt"` when choosing explicitly. Omitting `name`, passing `None`, or passing an empty string selects the configured default.

The shared methods on `HashManager` delegate to that default driver. The core `HashProvider` registers one `IHashManager` singleton and pins the `Hash` facade during asynchronous startup. The facade exposes driver selection, the shared operations, and these typed methods.

```text
async resolve(*args: object, **kwargs: object) -> IHashManager
setRounds(rounds: int) -> IHashManager
```

Await `Hash.resolve()` or `app.make(IHashManager)` to resolve the service explicitly. After pinning, synchronous helpers such as `Hash.needsRehash()` return their values directly. See the [facade stub](../../../support/facades/hash.pyi).

## Concrete drivers

### Argon2Hasher

```text
Argon2Hasher(*, memory: int = 65536, threads: int = 4, time: int = 3, executor: BoundedExecutor | None = None)
setMemory(memory: int) -> Self
setThreads(threads: int) -> Self
```

`memory` is in KiB, `threads` is the number of lanes, and `time` is the iteration cost. In `make()` and `setRounds()`, `rounds` sets the time cost. Constructor arguments, per-call overrides, and setters validate the complete cost combination. A failed validation leaves the previous configured costs in place.

### BcryptHasher

```text
BcryptHasher(*, rounds: int = 12, executor: BoundedExecutor | None = None)
```

`rounds` is the base-2 cost factor. bcrypt ignores the `memory` and `threads` arguments in the shared `make()` signature. For a password longer than 72 UTF-8 bytes, creating a bcrypt hash raises `ValueError` and verification against a valid bcrypt hash returns `False`.

Orionis checks this limit before passing the password to bcrypt. A multibyte character can occupy several bytes. The driver never truncates the password.

Both drivers use the shared hashing executor by default. When you pass your own `BoundedExecutor`, the caller owns it and closes it with `await executor.aclose()`. See the [configuration guide](configuration.md) for cost limits, executor capacity, and cancellation behavior.

## Exceptions

| Exception | Typical trigger |
| --- | --- |
| `HashConfigurationException` | A concrete driver rejects a cost passed to its constructor, a setter, or an applicable per-call override. |
| `HashDriverNotSupportedException` | The manager cannot resolve the explicit driver name. |
| `MissingHashDependencyException` | The selected native backend package could not be loaded. |
| `WorkQueueFullError` | The bounded executor cannot admit another operation. Imported from `orionis.support.concurrency`. |

The first three inherit from `HashException`. Typed bootstrap configuration can raise `TypeError` or `ValueError` before a driver is constructed. Executor or backend failures are distinct from a password mismatch. See the [hashing exceptions](../../exceptions.py) and [executor implementation](../../../support/concurrency.py).
