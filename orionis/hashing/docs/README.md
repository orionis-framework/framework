# Password hashing

`orionis.hashing` creates salted password hashes, verifies credentials, and checks whether a stored hash should be regenerated. It supports Argon2id by default and bcrypt through an explicit driver.

The application exposes a shared `HashManager` through the `Hash` facade. The manager selects and caches drivers. Each driver runs hashing and verification through a bounded executor.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Store, verify, and upgrade passwords | [Password storage](en/password-storage.md) | [Almacenamiento de contraseñas](es/password-storage.md) |
| Choose algorithms, costs, and executor capacity | [Configuration](en/configuration.md) | [Configuración](es/configuration.md) |
| Imports, signatures, and exceptions | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the entry points, operational rules, and a runnable example.
