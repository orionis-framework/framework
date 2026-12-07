# Application encryption

`orionis.encrypter` protects recoverable UTF-8 text using authenticated AES-GCM. It returns an opaque Base64 token for storage or transport and verifies the authentication tag before returning plaintext.

Application configuration supplies the cipher and key. `Encrypter` implements the synchronous `IEncrypter` contract, and the core provider exposes the singleton service through the `Crypt` facade during startup.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Encrypt, decrypt, and diagnose invalid tokens | [Encrypting values](en/encrypting-values.md) | [Cifrar valores](es/encrypting-values.md) |
| Configure keys and manage rotation | [Configuration](en/configuration.md) | [Configuración](es/configuration.md) |
| Imports, signatures, and errors | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the entry points, constraints, and a runnable example.
