# Encryption API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Imports

| Interface | Module |
| --- | --- |
| `Encrypter` | [`orionis.encrypter`](../../__init__.py) |
| `IEncrypter` | [`orionis.encrypter.contracts`](../../contracts/__init__.py) |
| `Crypt` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `EncrypterProvider` | [`orionis.encrypter.provider`](../../provider.py) |
| `Cipher` | [`orionis.foundation.config.app.enums`](../../../foundation/config/app/enums/__init__.py) |

## Encrypter and IEncrypter

```text
Encrypter(app: IApplication)
encrypt(plaintext: str) -> str
decrypt(payload: str) -> str
```

Construction reads `app.config("app.key")` and `app.config("app.cipher")`. Pass an application with normalized key bytes and a canonical cipher string. Key length is 16 bytes for `AES-128-GCM` and 32 bytes for `AES-256-GCM`. The [configuration guide](configuration.md) explains the additional key representations accepted at application startup.

`IEncrypter` declares both operations with the same signatures. Both methods run synchronously. `encrypt()` returns a Base64 string produced from non-empty UTF-8 text. `decrypt()` returns the authenticated UTF-8 plaintext. See [Encrypting values](encrypting-values.md) for the token format and examples.

| Class constant | Value |
| --- | --- |
| `SUPPORTED_CIPHERS` | `frozenset({"AES-128-GCM", "AES-256-GCM"})` |
| `AES_128_KEY_SIZE` | 16 bytes |
| `AES_256_KEY_SIZE` | 32 bytes |
| `GCM_IV_SIZE` | 12 bytes |
| `GCM_TAG_SIZE` | 16 bytes |
| `CBC_IV_SIZE`, `PKCS7_BLOCK_SIZE` | 16 bytes each, retained for legacy descriptions |

The instance builds its AES-GCM cipher from the supplied key at construction. Use a new instance for a different key or cipher. `Cipher` retains legacy CBC enum values for compatibility. The encrypter accepts the two entries in `SUPPORTED_CIPHERS`.

## Crypt facade and provider

```text
async Crypt.resolve(*args: object, **kwargs: object) -> IEncrypter
Crypt.encrypt(plaintext: str) -> str
Crypt.decrypt(payload: str) -> str
```

`Crypt.resolve()` awaits resolution of the `IEncrypter` binding. Once the core provider has pinned the facade, call `Crypt.encrypt()` and `Crypt.decrypt()` directly. For dependency injection, annotate a parameter with `IEncrypter` or use `await app.make(IEncrypter)`. See the [facade stub](../../../support/facades/encrypter.pyi).

The core `EncrypterProvider` implements these lifecycle hooks.

```text
register() -> None
async boot() -> None
```

`register()` binds the contract to `Encrypter` as a singleton. `boot()` awaits pinning so callers receive the synchronous result directly.

## Exceptions

| Operation | Condition | Exception |
| --- | --- | --- |
| Construction | A key other than `bytes`, including a string or `bytearray` | `TypeError` |
| Construction | Unsupported cipher or wrong key byte length | `ValueError` |
| `encrypt()` | Non-string, empty string, or text that fails UTF-8 encoding | `TypeError` for a non-string, `ValueError` for empty or unencodable text |
| `encrypt()` | Failure within GCM encryption or envelope creation | `RuntimeError("Encryption failed")` |
| `decrypt()` | Input other than a string | `TypeError` |
| `decrypt()` | Empty string, malformed Base64 or JSON, missing or mistyped fields, cipher mismatch, or wrong nonce length | `ValueError` |
| `decrypt()` | A null, empty, or wrong-length decoded tag, failed authentication, or invalid UTF-8 after authentication | `RuntimeError("Decryption failed")` |

The wrapper exceptions retain their causes through `__cause__`. For application responses, use an error message that avoids disclosing the token or failure details. Source [implementation](../../encrypter.py), [contract](../../contracts/encrypter.py), and [payload validation tests](../../../../tests/encrypter/test_payload_validation.py).
