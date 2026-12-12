# Orionis authentication and authorization

`orionis.auth` resolves identities from browser sessions, personal access tokens
and optional JWT access credentials. It evaluates permissions, roles and resource
policies and supports remember-me credentials and password recovery. It uses the application container,
HTTP request scopes, hashing and SQL-backed repositories. Browser authentication
also uses the application's session service.

The eager `AuthProvider` binds the public contracts and pins the `Auth` facade
at startup. The identity provider reads the configured ORM model. A guard resolves
credentials, the HTTP pipeline binds the authentication context to the request,
and the authorizer evaluates that context and the credential's restrictions.

| Topic | English | Español |
| --- | --- | --- |
| Identity models, guards and browser sessions | [Identity and sessions](en/identity-and-session.md) | [Identidad y sesiones](es/identity-and-session.md) |
| Permissions, roles and resource policies | [Authorization](en/authorization.md) | [Autorización](es/authorization.md) |
| Issue, restrict and revoke bearer credentials | [Personal access tokens](en/personal-access-tokens.md) | [Tokens personales](es/personal-access-tokens.md) |
| Signed access and rotating opaque refresh | [JWT](en/jwt.md) | [JWT](es/jwt.md) |
| Remember-me, password reset and email verification | [Account recovery](en/account-recovery.md) | [Recuperación de cuentas](es/account-recovery.md) |
| Configure guards and prepare SQL storage | [Configuration](en/configuration.md) | [Configuración](es/configuration.md) |
| Look up facade signatures, imports, contracts and exceptions | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[English index](en/README.md) · [Índice en español](README.es.md) · [Agent index](llms.txt)
