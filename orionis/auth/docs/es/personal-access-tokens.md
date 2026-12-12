# Tokens personales para APIs

Los tokens personales autentican clientes de API mediante `Authorization: Bearer <token>`.
Son credenciales opacas respaldadas por registros SQL, con vencimiento opcional
y revocación. Trata el valor devuelto como una cadena completa. La API pública
carece de claims JWT, intercambio de refresh tokens y un formato para que el
cliente descomponga el token. Esto describe la API de PAT; el
[servicio JWT](jwt.md) proporciona access firmado y refresh rotativo por separado.

## Emitir una credencial

Usa este handler en una aplicación Orionis inicializada, con una identidad
`IAuthorizable` persistida y configurada, hashing y las tablas de autenticación
creadas en la conexión del repositorio. Regístralo como POST en el pipeline web y
exige una sesión autenticada. Mantén la protección CSRF y asigna `tokens.create`
solo a las identidades autorizadas para emitir credenciales. Usa HTTPS para la
emisión y las peticiones posteriores a la API.

```python
from orionis.http import JSONResponse, response
from orionis.support.facades import Auth, DateTime


async def issue_read_token() -> JSONResponse:
    await Auth.authorize("tokens.create")
    issued = await Auth.createToken(
        "report-client",
        abilities=("reports.read",),
        expires_at=DateTime.now().add(days=7),
    )
    return response.json(
        {"token": issued.plain_text, "metadata": issued.toDict()},
        status_code=201,
        headers={"Cache-Control": "no-store"},
    )
```

`Auth.createToken(name, *, tokenable=None, abilities=None, expires_at=None)` devuelve
un `NewAccessToken` al esperarlo. La identidad actual es la propietaria por
defecto. Los servicios administrativos pueden pasar `tokenable` tras autorizar
el acceso a ese titular, que debe implementar `IAuthorizable` y tener una clave
persistida válida. Si falta el titular, lanza `AuthenticationException`. Una
petición autenticada con token provoca `AuthorizationException` incluso con
titular explícito. Una identidad incompatible o clave inválida provoca
`AuthException`. El repositorio lanza `TokenException` ante nombres, fechas o
colecciones de capacidades inválidos, o si no puede recuperar el token recién
insertado. El nombre y cada capacidad deben ser cadenas no vacías de hasta 255
caracteres. La colección admite hasta 256 valores distintos.

`NewAccessToken.plain_text` contiene el valor que se entrega una sola vez. La base
conserva un resumen SHA-256 indexado y `NewAccessToken.access_token` contiene los
metadatos inmutables de tipo `AccessToken`. `repr()` y el método `toDict()` omiten
el secreto. `NewAccessToken.toDict()` devuelve `{"access_token": <metadatos>}`.
Mantén el objeto de emisión fuera de serializadores genéricos, capturas y
registros que puedan leer `plain_text`. Las entidades se importan desde
`orionis.auth`.

## Autenticar y restringir un token

Exige una identidad de token en las rutas protegidas con `AuthenticateTokenMiddleware`
de `orionis.auth.middleware`. La resolución de identidad por sí sola admite
invitados. Cuando el guard autentica, añade el titular, el identificador de la
credencial y sus capacidades a la petición. Un token inválido, revocado o vencido
o un titular inexistente dejan la petición como invitada. Si el titular tiene
atributo `active`, debe valer `True`. El guard también comprueba que el tipo y la
clave de la identidad resuelta coincidan con el titular registrado.

Un conjunto explícito de capacidades restringe los permisos y las decisiones de
política de la identidad. `abilities=None` conserva el alcance de la identidad y
`abilities=()` establece una restricción sin capacidades permitidas. Un permiso
requiere la concesión al titular y, si hay restricción, que la credencial permita
ese nombre. Una política exige que la restricción permita la capacidad solicitada
y que la política apruebe la acción. El snapshot conserva la pertenencia a roles,
pero el middleware de roles rechaza las credenciales restringidas. Usa permisos
o políticas explícitas en rutas de API con token. [Guía de autorización](authorization.md)

Ejecuta el ejemplo de snapshot como un script de Python independiente.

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

## Vencimiento, revocación y mantenimiento

Un `expires_at: datetime` explícito sustituye la duración configurada. `None`
usa `auth.tokens.expiration` en minutos y el ajuste predeterminado deja el token
sin vencimiento. Una fecha con desplazamiento identifica un instante. Una fecha
sin desplazamiento usa `app.timezone`. Las fechas persistidas usan la zona de la
aplicación y `expires_at_us` conserva el instante exacto en microsegundos Unix.
Así se distinguen las horas locales repetidas incluso con columnas SQL sin
desplazamiento. Un token sin vencimiento guarda `NULL` en ambas columnas de
expiración. `auth:migrate` crea las tablas de tokens que falten con esa columna
`BIGINT` anulable. Usa migraciones de aplicación para actualizar tablas existentes.
[Almacenamiento y configuración](configuration.md)

`await Auth.revokeCurrentToken()` devuelve `True` si revocó un registro. Con
un token asociado, limpia el contexto de autenticación de la petición cuando el
repositorio devuelve su resultado, incluso si este indica que no hubo cambios.
Devuelve `False` si no hay token asociado.

Inyecta `IAccessTokenRepository` de `orionis.auth.contracts` en servicios de
confianza. Orionis lo vincula a `AccessTokenRepository`, que también se importa
desde `orionis.auth.tokens`. Todas estas operaciones son asíncronas. Autoriza al
llamador antes de administrar las credenciales de otra identidad.

| Método del repositorio | Resultado |
| --- | --- |
| `create(tokenable: IAuthorizable, name: str, *, abilities: Iterable[str] \| None = None, expires_at: datetime \| None = None) -> NewAccessToken` | Persiste una credencial y devuelve sus metadatos junto con el secreto de entrega única. |
| `findByPlainText(plain_text: str) -> AccessToken \| None` | Busca el valor del token mediante su resumen. Devuelve `None` si el registro es desconocido, revocado, vencido o inutilizable. |
| `touch(token_id: object) -> bool` | Actualiza `last_used_at` si el registro sigue vigente y sin revocar. |
| `revoke(token_id: object) -> bool` | Revoca un registro sin revocar e indica si cambió. |
| `revokeAll(tokenable: IAuthorizable) -> int` | Revoca los registros del titular aún sin revocar y devuelve cuántos actualizó. |
| `purgeExpired() -> int` | Borra registros vencidos o revocados y devuelve el total. Programa la limpieza física en la aplicación cuando corresponda. |

## Cómo consulta el guard el almacenamiento

El proveedor de modelos y el repositorio nativos pueden combinar las consultas de
token e identidad si comparten la misma conexión nativa exacta, la clave primaria
es entera o textual y la consulta con scopes mantiene una forma simple. Se
conservan los filtros de scopes, la hidratación, los eventos de recuperación y la
carga anticipada de relaciones. Los metadatos se validan antes de los callbacks de
la identidad. El modelo se vincula a la conexión consultada antes de ejecutar
callbacks y cargar relaciones, y conserva esa conexión al persistir. Las claves
enteras malformadas se descartan sin conversiones SQL inválidas.

El guard mantiene el `touch` condicional final tras resolver al titular. Si el
token vence o se revoca antes de esa escritura, falla la autenticación. La ruta
combinada usa dos sentencias en vez de tres para la consulta básica y el `touch`,
sin contar consultas adicionales de eventos o relaciones. La autenticación se
evalúa en cada petición. El guard usa lecturas separadas si el repositorio carece
de consulta combinada o indica que no puede usarla. Esto incluye redefiniciones de
`findByPlainText`, proveedores de identidad o conexiones personalizados, claves
UUID, conexiones distintas y scopes incompatibles. La consulta optimizada es
interna. Las pruebas ejercitan SQLite y compilan la sentencia combinada para los
dialectos admitidos. Comprueba la integración con los motores que despliegue tu
aplicación.

[Facade y contratos](api-reference.md) · [Repositorio](../../tokens/repository.py) · [Guard de tokens](../../guards/token_guard.py) · [Pruebas del repositorio](../../../../tests/auth/test_tokens.py) · [Pruebas de consulta combinada](../../../../tests/auth/test_token_combined.py) · [Pruebas de ocultación del secreto](../../../../tests/auth/entities/test_new_access_token.py) · [Pruebas HTTP](../../../../tests/auth/test_http.py)
