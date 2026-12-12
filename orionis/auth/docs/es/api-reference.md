# Referencia de API de `orionis.auth`

Usa `from orionis.support.facades import Auth` después de inicializar la
aplicación o inyecta `IAuthManager` desde `orionis.auth.contracts`. El mismo
contrato de gestor respalda ambos accesos. `orionis.auth` exporta los mixins
de modelo, las entidades y las excepciones. Las reexportaciones diferidas
conservan la identidad de cada objeto de su módulo de origen.

## Fachada Auth

Invoca directamente los métodos síncronos y usa `await` con todos los que
aparecen como `async def`. Las firmas omiten el parámetro de clase.
[Stub de la fachada](../../../support/facades/auth.pyi) · [Contrato del gestor](../../contracts/manager.py)

### Identidad de la petición

```text
def context() -> IAuthenticationContext: ...
def user() -> IAuthenticatable | None: ...
def identifier() -> object | None: ...
def check() -> bool: ...
def guest() -> bool: ...
def guard(name: str | None = None) -> IGuard: ...
```

`user()` e `identifier()` devuelven `None` para un invitado. `guard()` usa
el guard predeterminado al omitir el nombre. `context()` consulta el scope
actual y usa un contexto de invitado si no hay uno asociado.
`IAuthenticationContext` expone las propiedades de solo lectura `identity`,
`guard`, `abilities`, `credentialId`, `isAuthenticated` e `isGuest`, el método
síncrono `identifier()` y el asíncrono `authorization()`.
[Identidad y sesiones](identity-and-session.md)

### Cambios de sesión

```text
async def attempt(credentials: Mapping[str, object], *, remember: bool = False) -> bool: ...
async def login(identity: IAuthenticatable) -> None: ...
async def logout() -> None: ...
```

Los tres métodos usan el guard de sesión y requieren una petición HTTP activa.
`attempt()` devuelve `False` cuando el guard rechaza las credenciales.
`login()` inicia sesión para una identidad verificada por otro flujo.
[Operaciones de sesión](identity-and-session.md) · [Inicio de sesión persistente](account-recovery.md)

### Permisos y políticas

```text
async def authorization() -> IAuthorizationSnapshot: ...
async def can(permission: str) -> bool: ...
async def cannot(permission: str) -> bool: ...
async def canAny(permissions: Iterable[str]) -> bool: ...
async def canAll(permissions: Iterable[str]) -> bool: ...
async def hasRole(role: str) -> bool: ...
async def authorize(permission: str) -> None: ...
async def allows(ability: str, resource: object) -> bool: ...
async def denies(ability: str, resource: object) -> bool: ...
async def authorizeResource(ability: str, resource: object) -> None: ...
def registerPolicy(resource: type, policy: type[IPolicy]) -> None: ...
```

`authorize()` y `authorizeResource()` devuelven `None` si la comprobación
pasa y lanzan una excepción si falta autenticación o se deniega el acceso.
Con una política, `resource` es una instancia o su clase y `ability`
selecciona el método de política. Registra las clases de política durante la
inicialización de la aplicación. [Guía de autorización](authorization.md)

### Tokens personales

```text
async def createToken(
    name: str,
    *,
    tokenable: IAuthorizable | None = None,
    abilities: Iterable[str] | None = None,
    expires_at: datetime | None = None,
) -> NewAccessToken: ...

async def revokeCurrentToken() -> bool: ...
```

`tokenable=None` usa la identidad actual. Si proporcionas un propietario
explícito, el llamador debe haberlo autorizado. `abilities=None` conserva
los privilegios que el propietario ya tiene. Al omitir `expires_at`,
la emisión aplica el vencimiento predeterminado de la configuración.
`revokeCurrentToken()` actúa sobre la credencial de la petición y devuelve
si revocó una fila. [Tokens personales](personal-access-tokens.md)

## Imports públicos y extensiones

### JWT

Inyecta `IJwtTokenService` desde `orionis.auth.contracts`. Sus métodos asíncronos
son `issue(*, abilities) -> JwtTokenPair`, `refresh(refresh_token) -> JwtTokenPair`,
`revokeFamily(refresh_token) -> None`, `revokeAllFor(identity) -> int` y
`purgeExpired(*, limit=100) -> int`. `JwtTokenPair` se exporta desde `orionis.auth`
y `orionis.auth.entities`. Su método `toDict()` devuelve los metadatos públicos.
El serializador JSON HTTP predeterminado rechaza la serialización implícita del par.
Consulta [requisitos y ejemplos JWT](jwt.md) para la política de emisión.

Importa `JwtGuard` desde `orionis.auth.guards` y
`ResolveJwtIdentityMiddleware` / `AuthenticateJwtMiddleware` desde
`orionis.auth.middleware`. Configura la entidad `Jwt` de
`orionis.foundation.config.auth`. Al habilitar JWT, `AuthProvider` resuelve
el guard desde el contenedor y lo registra en el gestor nativo durante el arranque.

`Auth.revokeCurrentToken()` solo revoca PAT y lanza `AuthException` con JWT.
Revoca refresh mediante el servicio; el access no se revoca inmediatamente.

| Importa desde | Nombres y propósito |
| --- | --- |
| `orionis.auth` | `Authenticatable`, `Authorizable` y `MustVerifyEmail` son mixins de modelo. `AuthenticationContext` y `AuthorizationSnapshot` representan el estado de petición. `AccessToken` y `NewAccessToken` representan credenciales guardadas y recién emitidas. `Policy` es la clase base de las políticas. Las excepciones se enumeran abajo. |
| `orionis.auth.contracts` | `IAuthManager`, `IAuthenticatable`, `IAuthorizable`, `IAuthenticationContext` e `IAuthorizationSnapshot` describen servicios y datos de aplicación. `IGuard`, `ISessionGuard`, `IIdentityProvider`, `IAuthorizer`, `IPolicy`, `IPermissionRepository` e `IAccessTokenRepository` definen contratos de extensión. |
| `orionis.auth.middleware` | `ResolveIdentityMiddleware`, `ResolveSessionIdentityMiddleware` y `ResolveTokenIdentityMiddleware` vinculan la identidad. `AuthenticateMiddleware`, `AuthenticateSessionMiddleware`, `AuthenticateTokenMiddleware` y `GuestMiddleware` exigen un estado de autenticación. `RequirePermissionMiddleware`, `RequireRoleMiddleware` y `RequirePolicyMiddleware` verifican la autorización. |
| `orionis.auth.guards` | `SessionGuard`, `TokenGuard` y `JwtGuard` son los guards incorporados. Usa `await guard.resolve(request)` para resolver una credencial. |
| `orionis.auth.entities` | `GuardResult` contiene identidad, guard, capacidades e ID de credencial. JWT devuelve `None` sin credencial admitida y rechaza explícitamente un JWT presentado pero inválido. |
| `orionis.auth.authorization.registrar` | Inyecta `PermissionRegistrar` para administrar datos de roles y permisos. [Métodos del registrador](authorization.md) |
| `orionis.auth.passwords.broker` | Resuelve `PasswordBroker` para los flujos de restablecimiento. [Métodos del broker](account-recovery.md) |

Usa los bindings del contenedor para personalizar auth y mantén los datos de
petición en el scope. La vinculación interna de contextos, la construcción de
esquemas, la optimización de consultas de tokens y la cola de cookies son
mecanismos de implementación. [Proveedor](../../provider.py) · [Contratos](../../contracts/__init__.py)

## Excepciones

Importa estas excepciones desde `orionis.auth`. Las excepciones especializadas
de la tabla heredan de `AuthException`. La validación, la base de datos y el
código de aplicación también pueden lanzar sus propias excepciones.

| Excepción | Cuándo esperarla |
| --- | --- |
| `AuthException` | Falla una precondición general de auth, como intentar cambiar la sesión sin una petición HTTP activa. |
| `AuthenticationException` | Falta una identidad o credencial requerida. El manejador HTTP predeterminado responde 401. El middleware de sesión de navegador puede redirigir. |
| `AuthorizationException` | Se denegó un permiso o acceso a un recurso, o la credencial actual no admite la operación. El manejador HTTP predeterminado responde 403. |
| `AuthConfigurationException` | Faltan ajustes obligatorios del middleware de autorización o son inválidos para la operación. |
| `GuardNotFoundException` | El gestor carece de un registro para el nombre de guard solicitado. |
| `IdentityProviderException` | Falló la resolución del modelo de identidad nativo o su validación de contrato. |
| `PolicyNotFoundException` | La evaluación llegó a resolver la política o capacidad y no encontró la clase de política o un método invocable. |
| `TokenException` | Falló la emisión del token o la validación de datos de credenciales. Un bearer rechazado normalmente deja la petición sin autenticar. |
| `JwtAuthenticationException` | Access JWT inválido; HTTP 401 con Bearer invalid_token. |
| `JwtRequestException` | Transporte bearer ambiguo; HTTP 400 con Bearer invalid_request. |
| `JwtRefreshException` | Refresh inválido o inutilizable; HTTP 400 genérico. |
| `JwtStorageException` | Fallo SQL de estado/identidad JWT; HTTP 503, no autenticación como invitado. |

[Índice en español](README.md) · [Configuración](configuration.md) · [English](../en/api-reference.md)
