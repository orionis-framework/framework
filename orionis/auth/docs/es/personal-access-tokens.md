# Tokens personales para APIs

Los tokens personales representan una identidad authorizable sin una sesión de navegador. El cliente envía `Authorization: Bearer <token>`; el guard valida secreto, registro, vencimiento y dueño. Son tokens opacos, no JWT ni un sistema de refresh tokens.

## Emitir y mostrar una sola vez

```python
from orionis.http import response
from orionis.support.facades import Auth, DateTime


async def issue_read_token():
    issued = await Auth.createToken(
        "report-client",
        abilities=("reports.read",),
        expires_at=DateTime.now().add(days=7),
    )
    return response.json({"token": issued.plain_text, "metadata": issued.toDict()}, 201)
```

Protege este handler con autenticación de sesión, CSRF y autorización para emitir credenciales. Las peticiones autenticadas con token no pueden emitir otros mediante `Auth.createToken`. El dueño por defecto es la identidad actual; `tokenable=` permite uno explícito desde código confiable y debe implementar `IAuthorizable`.

El secreto aparece solo en `NewAccessToken.plain_text`. `repr` y `toDict()` lo omiten. Entrégalo una vez por un canal protegido y no lo registres. `AccessToken` conserva metadata inmutable; el repositorio guarda un digest, no un secreto recuperable.

El parámetro `expires_at` con desplazamiento identifica un instante. Un vencimiento sin desplazamiento usa `app.timezone`. El repositorio guarda `created_at`, `updated_at`, `last_used_at`, `revoked_at` y `expires_at` en la zona de `config/app.py`. Para comprobar el vencimiento usa además `expires_at_us`, el instante exacto en microsegundos Unix. Así distingue las dos ocurrencias de una hora local repetida incluso en columnas SQL sin desplazamiento. Un token sin vencimiento guarda `NULL` en ambas columnas de expiración.

`auth:migrate` crea la tabla de tokens con `expires_at_us` de tipo `BIGINT` anulable.

## Restringir permisos

```python
from orionis.auth import AuthorizationSnapshot

snapshot = AuthorizationSnapshot(
    permissions={"reports.read", "reports.delete"},
    roles={"analyst"},
    abilities={"reports.read"},
)
assert snapshot.can("reports.read")
assert not snapshot.can("reports.delete")
assert snapshot.hasRole("analyst")
```

El snapshot puede indicar un rol, pero el middleware de roles rechaza credenciales restringidas para no saltarse el límite. Usa permisos o políticas. `abilities=None` no añade restricción; `abilities=()` no admite capacidades. No emitas tokens amplios para resolver permisos mal configurados.

## Revocar y mantener registros

En una petición token, `await Auth.revokeCurrentToken()` devuelve si revocó la credencial actual. `AccessTokenRepository` expone `create`, `findByPlainText`, `touch`, `revoke`, `revokeAll` y `purgeExpired`, todos asíncronos. Inyéctalo o su contrato en administración confiable. `revokeAll(owner)` requiere autorización del llamador para administrar al dueño.

La validación rechaza credenciales malformadas, expiradas o revocadas. Si la identidad expone `active`, su valor debe ser `True` antes de registrar el uso del token; las identidades personalizadas sin ese atributo opcional siguen admitidas. Las claves de dueño utilizan la validación compartida de claves escalares con longitud limitada. El repositorio consulta por índice el digest SHA-256, sin comparar un secreto en texto plano almacenado. La consulta ORM combinada conserva la conexión exacta antes de callbacks retrieved o carga de relaciones; las escrituras posteriores permanecen en esa conexión. No bases lógica del cliente en parsear la representación del identificador/secreto.

## Configuración

`AUTH_TOKEN_TABLE` vale `personal_access_tokens`, `AUTH_TOKEN_EXPIRATION` es `None` (sin vencimiento automático) y `AUTH_TOKEN_SECRET_BYTES` es 40, validado entre 32 y 128. La expiración configurada usa minutos; `expires_at` acepta fecha explícita. Limita la duración deliberadamente y programa tu propia tarea `purgeExpired` para limpieza física. El vencimiento impide acceso aunque siga existiendo el registro.

Evidencia: [manager](../../manager.py), [guard](../../guards/token_guard.py), [repositorio](../../tokens/repository.py), [config de tokens](../../../foundation/config/auth/entities/tokens.py). Pruebas: [tokens](../../../../tests/auth/test_tokens.py), [redacción del secreto](../../../../tests/auth/entities/test_new_access_token.py), [HTTP](../../../../tests/auth/test_http.py). Relacionado: [autorización](authorization.md).
