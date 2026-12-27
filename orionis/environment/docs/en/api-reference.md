# Environment API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Imports

| Name | Module |
| --- | --- |
| `Env`, `env` | [`orionis.environment`](../../__init__.py) |
| `IEnv` | [`orionis.environment.contracts.env`](../../contracts/env.py) |
| `DotEnv` | [`orionis.environment.core.dot_env`](../../core/dot_env.py) |
| `EnvironmentCaster` | [`orionis.environment.dynamic.caster`](../../dynamic/caster.py) |
| `IEnvironmentCaster` | [`orionis.environment.contracts.caster`](../../contracts/caster.py) |
| `EnvironmentValueType` | [`orionis.environment.enums`](../../enums/__init__.py) |
| `ValidateKeyName`, `ValidateTypes` | [`orionis.environment.validators`](../../validators/__init__.py) |
| `SecureKeyGenerator` | [`orionis.environment.key.key_generator`](../../key/key_generator.py) |
| `Cipher` | [`orionis.foundation.config.app.enums`](../../../foundation/config/app/enums/__init__.py) |

The package root exports `Env` and `env`. The other interfaces live in their defining modules or subpackages.

## Env and env

```text
env(key: str, default: object | None = None) -> Any
Env.get(key: str, default: object | None = None) -> Any
Env.set(key: str, value: object, type_hint: str | EnvironmentValueType | None = None, *, only_os: bool = False) -> bool
Env.unset(key: str, *, only_os: bool = False) -> bool
Env.all() -> dict[str, Any]
Env.reload() -> bool
```

`Env` implements `IEnv` with synchronous class methods. `env()` delegates to `Env.get()`.

Use `Env.get()` directly in editable configuration files. The return annotation
is `Any` because the stored value determines the type at runtime. The default
applies only to missing keys. Keep the field annotation and let the configuration
class validate the parsed value.

| Operation | Result and scope |
| --- | --- |
| `get()`, `env()` | Return the parsed current process value, or the exact default for an absent key. A present empty or null value may parse to `None`. |
| `set()` | Serialize a value and return `True` after assigning it. The default writes the selected file, its cache, and the process. |
| `unset()` | Remove the value and return `True`, including when it was already absent. |
| `all()` | Return a new dictionary of parsed entries from the cached file snapshot. |
| `reload()` | Re-read the selected file, refresh the snapshot, and return `True` on success. Reload failures wrapped by `DotEnv` propagate as `RuntimeError`. The facade returns `False` if an `OSError` or `ValueError` reaches it directly, such as an inaccessible file on first initialization. |

Pass `only_os=True` to limit `set()` or `unset()` to the current process after initialization. The first facade call can still load or create the backing file. See [Dotenv operations](operations-and-reference.md) and the [facade implementation](../../facade.py).

## DotEnv and file selection

```text
DotEnv(path: str | None = None)
```

Use a direct constructor for an explicit path before the first successful initialization in the process. The default resolves `.env` from the working directory at initialization. Later facade calls and constructors share that instance. `DotEnv` has instance methods `get()`, `set()`, `unset()`, `all()`, and `reload()` with the same parameter lists as the facade. Its `reload()` returns `True` or raises `RuntimeError`.

## Typed conversion and validators

```text
EnvironmentCaster(raw: object)
get() -> object
to(type_hint: str | EnvironmentValueType) -> str
parseTyped(value_str: str) -> object
supportedTypes() -> frozenset[str]
```

`IEnvironmentCaster` declares `get()` and `to()`. Construction recognizes a type prefix in strings. `get()` decodes the selected type or returns the untyped value. `to()` selects a conversion on that caster and returns a prefixed string. Pass a lower-case type name or enum to `to()`. Use `parseTyped()` with a complete recognized prefixed string.

`EnvironmentValueType` and `supportedTypes()` describe `base64`, `path`, `str`, `int`, `float`, `bool`, `list`, `dict`, `tuple`, and `set`. See [Typed configuration](typed-configuration.md) for inference, conversion rules, and examples.

```text
ValidateKeyName(key: str) -> str
ValidateTypes(*, value: str | float | bool | list | dict | tuple | set, type_hint: str | EnvironmentValueType | None = None) -> str
```

`ValidateKeyName()` returns a name matching `[A-Z][A-Z0-9_]*`. `ValidateTypes()` returns the canonical hint when provided or the supported base type name when inferred. The callable also accepts `int` values at runtime.

## Key generation

```text
SecureKeyGenerator.generate(cipher: str | Cipher = Cipher.AES_256_GCM) -> str
```

`generate()` returns a random key in `base64:` form for the requested cipher. AES-128 uses 16 bytes and AES-256 uses 32 bytes. The generator accepts exact cipher strings or `Cipher` enum members, including legacy CBC identifiers. Application encryption accepts authenticated GCM ciphers. Generation occurs in memory. See [encryption manual](../../../encrypter/docs/en/README.md) for provisioning or replacing `APP_KEY`.

## Errors

| Exception | Common trigger |
| --- | --- |
| `TypeError` | Public key of the wrong type, unsupported value class with an explicit `Env.set()` hint, or a mismatched typed payload. |
| `ValueError` | Invalid public key name, invalid typed conversion, invalid Base64, or a value that cannot enter the process environment. |
| `RuntimeError` | Unknown type hint in `Env.set()` or failure wrapped by `DotEnv` during initialization or reload. |
| `OSError` | File access or persistence failure. |

Use exception types for control flow. The optional default in `get()` only handles absence. Some errors retain a cause for diagnosis. Keep credentials, complete environment snapshots, and sensitive values out of logs.
