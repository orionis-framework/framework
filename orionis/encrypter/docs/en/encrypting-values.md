# Encrypt and recover text

Use `Encrypter` to protect text you need to recover later. For password storage, use the [hashing service](../../../hashing/docs/en/README.md). See [configuration and key lifecycle](configuration.md) before storing tokens that need to survive deployments.

## Test a round trip and verify tamper rejection

The public methods accept nonempty strings. A standalone test can pass a configuration double with the normalized key as `bytes` and the selected cipher as a string. This example generates ephemeral keys for both AES-GCM variants. It inspects a token to change one ciphertext byte and verifies that decryption fails.

```python
import base64
import json
from secrets import token_bytes
from typing import cast

from cryptography.exceptions import InvalidTag

from orionis.encrypter import Encrypter
from orionis.foundation.contracts.application import IApplication


class ConfigStub:
    def __init__(self, key: bytes, cipher: str) -> None:
        self.settings = {"app.key": key, "app.cipher": cipher}

    def config(self, name: str) -> object:
        return self.settings[name]


for cipher, key_size in (("AES-128-GCM", 16), ("AES-256-GCM", 32)):
    app = cast(IApplication, ConfigStub(token_bytes(key_size), cipher))
    encrypter = Encrypter(app)

    plaintext = "café"
    token = encrypter.encrypt(plaintext)
    assert encrypter.decrypt(token) == plaintext

    envelope = json.loads(base64.b64decode(token, validate=True))
    assert envelope["cipher"] == cipher
    modified = bytearray(base64.b64decode(envelope["value"], validate=True))
    modified[0] ^= 1
    envelope["value"] = base64.b64encode(modified).decode("ascii")
    tampered = base64.b64encode(json.dumps(envelope).encode("utf-8")).decode("ascii")

    try:
        encrypter.decrypt(tampered)
    except RuntimeError as error:
        assert isinstance(error.__cause__, InvalidTag)
    else:
        raise AssertionError("Tampered ciphertext was accepted")
```

## Use encryption in a running application

Import `Crypt` from `orionis.support.facades`. The core provider binds `IEncrypter` as a singleton and pins the facade during asynchronous startup. After startup, `Crypt.encrypt()` and `Crypt.decrypt()` are ordinary synchronous calls. In a standalone application entry point, complete `await app.boot()` before using these facade methods. `app.create()` registers providers and leaves their asynchronous boot hooks pending. [Application lifecycle](../../../foundation/docs/en/README.md)

Resolve a service explicitly with `await app.make(IEncrypter)` or `await Crypt.resolve()`. Constructors or handlers resolved by the container can declare an `IEncrypter` dependency. Call `encrypt()` and `decrypt()` synchronously on the resolved service. The helper below expects an application that has already completed startup.

```python
from orionis.encrypter.contracts import IEncrypter
from orionis.foundation.contracts.application import IApplication
from orionis.support.facades import Crypt


async def encryption_smoke_check(app: IApplication) -> None:
    token = Crypt.encrypt("booking-42")
    assert Crypt.decrypt(token) == "booking-42"

    encrypter = await app.make(IEncrypter)
    assert encrypter is await Crypt.resolve()
    assert encrypter.decrypt(token) == "booking-42"
```

`Stringable` uses the facade, as does the default registration controller to protect a user identifier. View globals resolve `IEncrypter` from the application, and MCP state receives the contract through injection. [Stringable](../../../support/types/stringable.py) · [Registration controller](../../../http/default/controllers/register_controller.py) · [View globals](../../../view/globals/bcrypt.py) · [MCP state](../../../mcp/state.py)

## Store and handle tokens

- Serialize structured values to a nonempty text format such as JSON before encryption. The returned `str` is standard Base64 containing a JSON envelope with `iv`, `value`, `tag`, and `cipher`. The binary fields use standard Base64 too. Preserve the full token when storing or transporting it. JSON, both Base64 layers, the nonce, and the tag all increase its size.
- Each encryption generates a fresh 12-byte nonce. Decryption uses the 16-byte GCM tag to authenticate the ciphertext with the selected key and nonce before decoding plaintext as UTF-8. The cipher field must match the service configuration. An existing compatible GCM token remains readable with the original key and cipher. Legacy CBC tokens are rejected.
- The envelope carries no expiration, key identifier, or associated application context. Authorize the caller and enforce any lifetime, replay, and tenant rules at the application boundary. Keep plaintext and keys out of logs.
- Calls are synchronous and buffer complete values. The singleton reuses one `AESGCM` object and each operation owns its nonce and working data. Use a separate authenticated streaming design for large files. Recreate the service to change its key or cipher.

## Handle failures

Pass strings to both methods. Empty values, text that cannot be encoded as UTF-8, malformed Base64 or JSON, a mismatched cipher, and an invalid nonce size fail validation. The Base64 decoder rejects whitespace in the token and its binary fields. Structurally valid envelopes with a null, empty, or wrong-sized tag raise `RuntimeError("Decryption failed")`, as do failed GCM authentication and failed UTF-8 decoding after decryption. Treat rejected tokens as invalid input at the boundary and keep exception causes and traces internal. The [API reference](api-reference.md) distinguishes validation failures from cryptographic errors.

[Module index](README.md) · [Español](../es/encrypting-values.md)
