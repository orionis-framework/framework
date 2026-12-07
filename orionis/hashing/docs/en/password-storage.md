# Store, verify, and upgrade passwords

Hash a password when it is set and verify the submitted candidate at login. Orionis uses Argon2id by default and supports bcrypt for existing records. See [configuration](configuration.md) for cost and worker limits and the [API reference](api-reference.md) for signatures.

## Store and verify a password

1. Apply your application's password policy to the submitted text before hashing.
2. Call `await Hash.make(password)` and store the complete returned string in a column that can hold the supported formats. Each call creates a fresh salt, so two calls with the same password can produce different strings.
3. At login, load the encoded hash from trusted credential storage and call `await Hash.check(candidate, stored_hash)`. Treat the Boolean result as the password check. The application owns rate limiting, session creation, record updates, and the response to a failed login.

After the application's provider startup, use `Hash` from `orionis.support.facades` or inject `IHashManager` from `orionis.hashing.contracts`. The core `HashProvider` binds the manager as a singleton and pins the facade during boot. Standalone code can instantiate `Argon2Hasher` or `BcryptHasher` directly. Keep passwords and encoded hashes out of logs. For application values that must be recovered later, use the [encrypter](../../../encrypter/docs/en/README.md).

## Upgrade after successful verification

Call `needsRehash(stored_hash)` synchronously after a successful `check()`. It compares the encoded parameters with the current driver's policy. Both cheaper and costlier compatible hashes can differ from that policy. Set the desired target policy before rolling out a change.

The verification, policy check, and hash creation are separate calls. Generate a replacement only when verification succeeds and a change is required. Have the application persist it conditionally on the stored hash still matching the verified snapshot. That avoids overwriting a password reset or another concurrent update. The default identity provider checks through its injected manager. The application owns any login-time upgrade. [Identity provider](../../../auth/identity/provider.py)

The example uses reduced costs to test the flow with synthetic credentials.

```python
import asyncio

from orionis.hashing import Argon2Hasher
from orionis.hashing.contracts import IHasher


async def verify_password(
    hasher: IHasher,
    candidate: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    if not await hasher.check(candidate, stored_hash):
        return False, None
    if hasher.needsRehash(stored_hash):
        return True, await hasher.make(candidate)
    return True, None


async def main() -> None:
    # Reduced costs for this test only.
    old = Argon2Hasher(memory=32, threads=1, time=1)
    current = Argon2Hasher(memory=64, threads=1, time=2)

    candidate = "example password"
    stored_hash = await old.make(candidate)

    assert await verify_password(current, "wrong password", stored_hash) == (
        False,
        None,
    )
    valid, replacement = await verify_password(current, candidate, stored_hash)
    assert valid and replacement is not None
    assert replacement != stored_hash
    assert not current.needsRehash(replacement)
    assert await verify_password(current, candidate, replacement) == (True, None)


asyncio.run(main())
```

## Migrate records between algorithms

`Hash.make()`, `Hash.check()`, and `Hash.needsRehash()` use the configured default. When switching from bcrypt to Argon2id, select the driver for the record explicitly with `Hash.driver("bcrypt")` or `manager.driver("bcrypt")`. Use a trusted stored algorithm label or a validated format from your own credential store. On a successful check, write the replacement using the configured target driver. If you store a driver label, update it with the hash in the same conditional write.

Call this example in an application that has booted its providers. It returns a replacement for the application to persist. During a bcrypt-to-Argon2id rollout the configured default is `argon2` and `stored_driver` can be `bcrypt` for existing records.

```python
from typing import Literal

from orionis.support.facades import Hash


async def verify_stored_password(
    candidate: str,
    stored_hash: str,
    stored_driver: Literal["argon2", "bcrypt"],
) -> tuple[bool, str | None]:
    verifier = Hash.driver(stored_driver)
    if not await verifier.check(candidate, stored_hash):
        return False, None

    if stored_driver == Hash.getDefaultDriver() and not Hash.needsRehash(stored_hash):
        return True, None

    return True, await Hash.make(candidate)
```

The bcrypt driver verifies compatible hashes with the `$2a$`, `$2b$`, `$2x$`, and `$2y$` markers. Newly generated bcrypt hashes use `$2b$`. A compatible legacy prefix can therefore require rehash at the same cost. The `argon2` driver generates Argon2id and can verify compatible Argon2 family records, including Argon2i and Argon2d with the installed backend. [Hash-format regression tests](../../../../tests/hashing/test_invalid_hashes.py)

## Handle failed checks and service errors

- For a string hash, a wrong password, an empty hash, an unsupported format for the selected driver, or invalid encoding yields `False` on verification. `needsRehash()` can return `True` for an unusable or foreign hash. Require a successful match before using that result to replace a credential.
- The public methods expect strings for the password and stored hash. Validate input types at the application boundary. Backend type or encoding errors can propagate independently of the Boolean result.
- bcrypt accepts passwords up to 72 UTF-8 bytes. `make()` raises `ValueError` for an oversized candidate. `check()` returns `False` when an oversized candidate is compared with a valid bcrypt hash. Preserve the submitted string and use an appropriate driver and application policy for longer passwords.
- `make()` and `check()` perform native work on a bounded hashing executor. Verification uses the costs encoded in the stored record. Treat `WorkQueueFullError`, invalid configuration, and missing dependencies as operational failures. See [configuration and execution limits](configuration.md) and the [API reference](api-reference.md).

[Module index](README.md) · [Authentication](../../../auth/docs/en/README.md) · [Español](../es/password-storage.md)
