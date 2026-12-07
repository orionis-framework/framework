# Application key and cipher

## Configure the application

The stock `config/app.py` loads these settings into Foundation's validated application configuration.

| Setting | Environment variable | Accepted values and default |
| --- | --- | --- |
| `app.cipher` | `APP_CIPHER` | `AES-128-GCM` or `AES-256-GCM`. The default is `AES-256-GCM`. |
| `app.key` | `APP_KEY` | A secret that normalizes to exactly 16 bytes for AES-128-GCM or 32 bytes for AES-256-GCM. When the resolved key is `None`, Foundation generates and persists a key. |

Supply a random key in the `base64:` representation produced by Orionis. Foundation also accepts non-empty plain text, which it encodes as UTF-8, and immutable `bytes` in programmatic configuration. Length checks use bytes after normalization. Invalid Base64 or a wrong key length raises `ValueError`. An explicit empty key or an unsupported key type raises `TypeError` when passed to the configuration entity. The application environment reader treats an empty environment string as missing.

Foundation accepts a `Cipher` enum member or a matching name or value. It strips surrounding whitespace and ignores case when normalizing a string. `Encrypter(app)` expects the canonical cipher string and normalized bytes from `app.config()`. Legacy CBC values are rejected by application configuration before key generation or persistence. [Stock configuration](../../../../config/app.py) · [Configuration entity](../../../foundation/config/app/entities/app.py) · [API reference](api-reference.md)

## Generate and store a key

From a project root with the checkout launcher, run the built-in command below. The installed CLI accepts the same command as `orionis key:generate`.

```shell
python -B reactor key:generate
```

Application bootstrap can generate a key first when it resolves `app.key` to `None`. In that case the command reports that `APP_KEY` is already set. The command preserves an existing key and exits with status 0. Its `--force` flag defaults to false and replaces the stored key when supplied. The command generates a key for the configured cipher, writes `APP_KEY` through `Env.set()` to the application's dotenv file and current process environment, and reports a save failure with status 1. [Command source](../../../console/commands/support/key_generate.py)

For provisioning code that manages secret storage separately, generate a value in memory with `SecureKeyGenerator.generate(cipher)`. This example checks the two supported key sizes without displaying the generated values.

```python
from base64 import b64decode

from orionis.environment.key.key_generator import SecureKeyGenerator


for cipher, size in (("AES-128-GCM", 16), ("AES-256-GCM", 32)):
    encoded_key = SecureKeyGenerator.generate(cipher)
    assert encoded_key.startswith("base64:")
    assert len(b64decode(encoded_key.removeprefix("base64:"), validate=True)) == size
```

Provision a stable key and cipher before starting workers that must read the same tokens. Store the key in the deployment's secret store and protect any dotenv file or compiled bootstrap snapshot that contains it. [Key generator](../../../environment/key/key_generator.py) · [Bootstrap caching](../../../foundation/docs/en/paths-and-caching.md)

## Activate a configuration change

`Application.create()` loads configuration and registers the core provider. Its asynchronous boot hook pins `Crypt` to the `IEncrypter` singleton. A headless application can finish that startup with `await app.boot()`. After pinning, call `Crypt.encrypt()` and `Crypt.decrypt()` synchronously. See [Protect and recover application values](encrypting-values.md).

The singleton reads its cipher and key once and constructs its AES-GCM primitive at initialization. To adopt a changed key or cipher, deploy the updated configuration and restart the affected processes. If compiled bootstrap caching is enabled, include any configuration sources that changed in the invalidation plan and rebuild the snapshot as needed. An already-running singleton continues using the key loaded at startup, even if `APP_KEY` or the runtime configuration changes. [Encrypter provider](../../provider.py)

## Rotate a key or migrate CBC records

Each encrypter instance uses a single key and cipher, and the token's cipher field only identifies the algorithm. A rotation workflow must track which configuration owns each stored record. Before changing the key or cipher, inventory ciphertext and backups that still need the old configuration, retain the old secret securely, and choose a migration or versioned read strategy. In a migration, decrypt with the original configuration, re-encrypt with the destination configuration, and make the update resumable by recording which version produced each stored token. Keep both deployments' readers aligned with the migration.

Current application encryption accepts GCM only. For legacy CBC data, recover trusted records with the previous framework version and the original key in a controlled offline process, verify the records against an independent trusted source where possible, and re-encrypt them with GCM. CBC has no authentication tag, so a successful legacy decryption cannot verify integrity.

[Module index](README.md) · [Español](../es/configuration.md)
