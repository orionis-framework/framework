# Password hashing

Store the encoded value returned by `make()` and verify credentials with `check()`. After a successful check, use `needsRehash()` to decide whether to generate a replacement and persist it through the application.

## Where to start

| Goal | Guide |
| --- | --- |
| Hash and verify a password, upgrade costs, or handle records from different algorithms | [Password storage](password-storage.md) |
| Set driver defaults, understand worker capacity, or supply a dedicated executor | [Configuration](configuration.md) |
| Check an import, method signature, return value, or exception | [API reference](api-reference.md) |

## Components and prerequisites

- `HashManager` implements `IHashManager` and delegates to the configured driver. The core provider binds a singleton and pins the `Hash` facade during asynchronous startup.
- `Argon2Hasher` and `BcryptHasher` implement `IHasher`. `make()` and `check()` are async. Driver selection and `needsRehash()` are synchronous on the resolved service.
- The default executor bounds hashing and verification across both drivers in one process. The selected hash parameters still determine the work each request requires.

Orionis requires Python 3.14 or later and declares `pwdlib[argon2,bcrypt]` as a base dependency. See the [dependency manifest](../../../../pyproject.toml). Use the concrete drivers for isolated work or resolve the facade after application startup.

Related manuals [authentication](../../../auth/docs/en/README.md) · [encryption](../../../encrypter/docs/en/README.md).

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
