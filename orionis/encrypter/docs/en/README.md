# Application encryption

Use `orionis.encrypter` when an application needs to recover stored text later. An `Encrypter` instance uses one configured key and cipher. Each encryption generates a fresh nonce and produces a token containing an authentication tag.

## Where to start

| Goal | Guide |
| --- | --- |
| Protect and recover a value, store tokens, or handle decryption failures | [Encrypting values](encrypting-values.md) |
| Configure `APP_KEY` and `APP_CIPHER`, bootstrap the provider, or rotate a key | [Configuration](configuration.md) |
| Check an import, signature, constant, or exception | [API reference](api-reference.md) |

## Components and prerequisites

- `Encrypter` implements `IEncrypter` with synchronous `encrypt()` and `decrypt()` methods.
- The application's configuration normalizes the key to bytes. Direct construction reads the normalized key and a canonical cipher string.
- `EncrypterProvider` registers a singleton and pins `Crypt` during async application startup so facade methods can be called synchronously.

Orionis requires Python 3.14 or later and installs `cryptography` and `msgspec` as base dependencies. See the [dependency manifest](../../../../pyproject.toml) for the bounds in this checkout.

See [application startup](../../../foundation/docs/en/README.md) for bootstrap and [password hashing](../../../hashing/docs/en/README.md) for password storage.

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
