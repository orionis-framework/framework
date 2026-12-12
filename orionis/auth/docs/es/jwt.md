# Tokens JWT de acceso y renovación

El guard `jwt` verifica un token de acceso firmado y recupera la identidad
actual con `IIdentityProvider`. Después, Orionis aplica los permisos del usuario,
las políticas de recursos y las restricciones de la credencial. Verificar el
acceso no requiere consultar las tablas de tokens.

**Revocar la renovación de una familia permite que sus JWT de acceso sigan en
uso hasta que venzan, incluida la tolerancia de reloj.** Una identidad
inhabilitada o un permiso retirado pueden impedir el acceso antes. PAT permite
revocar una credencial de acceso individual con efecto inmediato.

## Instalación y configuración

Instala `orionis[jwt]` en la aplicación. Para trabajar en este checkout, ejecuta
`uv sync --locked --extra jwt`. JWT está deshabilitado por defecto.

Provisiona claves RSA de al menos 3072 bits fuera del repositorio. Restringe
el acceso al archivo PEM privado sin contraseña al emisor. Dedica la clave de
firma a JWT y conserva `APP_KEY` para los servicios que ya la utilizan. La
generación de claves, los archivos de contraseña y la firma con KMS/HSM quedan
fuera del cargador PEM integrado.

Con la configuración de autenticación de la plantilla, establece estos valores
en el `.env` del emisor. Sustituye los identificadores y rutas del ejemplo por
los de tu aplicación. Conserva `AUTH_API_GUARD` en su valor predeterminado,
`token`, para seleccionar JWT por ruta. Usa `AUTH_API_GUARD=jwt` si JWT debe ser
el guard predeterminado de la API.

```dotenv
AUTH_JWT_ENABLED=true
AUTH_JWT_ISSUER=https://auth.example.invalid
AUTH_JWT_AUDIENCE=https://api.example.invalid
AUTH_JWT_CLIENT_ID=first-party-client
AUTH_JWT_PUBLIC_KEYS='{"key-2026":"/run/secrets/jwt/public.pem"}'
AUTH_JWT_PRIVATE_KEY=/run/secrets/jwt/private.pem
AUTH_JWT_ACTIVE_KID=key-2026
AUTH_JWT_ALLOWED_SCOPES='["reports.read","update"]'
```

En Windows, sustituye los dos ajustes de PEM por rutas absolutas de Windows.
Las barras diagonales permiten escribir las rutas directamente en el objeto JSON.

```dotenv
AUTH_JWT_PUBLIC_KEYS='{"key-2026":"C:/secrets/jwt/public.pem"}'
AUTH_JWT_PRIVATE_KEY=C:/secrets/jwt/private.pem
```

Un verificador utiliza el mismo emisor, audiencia, identificador de cliente y
claves públicas de confianza. Omite `AUTH_JWT_PRIVATE_KEY` y `AUTH_JWT_ACTIVE_KID`
en ese despliegue. Solo el emisor necesita las tablas de renovación. Las claves
se cargan desde archivos locales al arrancar y la configuración guarda sus rutas.

Con JWT habilitado, los tres identificadores de confianza deben ser cadenas
imprimibles de entre 1 y 255 caracteres. En un archivo dotenv, encierra el mapa
de claves y la lista de scopes entre comillas simples y usa comillas dobles para
las cadenas interiores. Si configuras directamente el entorno del proceso, pasa
el objeto o la lista JSON sin las comillas exteriores de dotenv.
Si un identificador parece un número, un booleano o un
valor nulo, conserva su texto con `str:`, como en `AUTH_JWT_CLIENT_ID=str:123`.
Omite los ajustes opcionales o asígnales `null`. Con JWT deshabilitado, el emisor,
la audiencia y el identificador de cliente tienen como valor predeterminado la
cadena vacía. Omite esas variables o usa `str:` para expresar una cadena vacía.

| Campo de `auth.jwt` | Variable de entorno | Valor predeterminado | Significado |
| --- | --- | --- | --- |
| `enabled` | `AUTH_JWT_ENABLED` | `false` | Habilita el perfil JWT. El guard de la API se selecciona por separado. |
| `issuer` | `AUTH_JWT_ISSUER` | `""` | Emisor exacto aceptado en `iss`. |
| `audience` | `AUTH_JWT_AUDIENCE` | `""` | Audiencia exacta aceptada en `aud`. |
| `client_id` | `AUTH_JWT_CLIENT_ID` | `""` | Identificador exacto del cliente propio. |
| `algorithm` | `AUTH_JWT_ALGORITHM` | `PS256` | Fija un algoritmo para el perfil, `PS256` o `RS256`. |
| `public_keys` | `AUTH_JWT_PUBLIC_KEYS` | `{}` | Asocia cada ID de clave ASCII de confianza con la ruta absoluta de su PEM público. |
| `private_key` | `AUTH_JWT_PRIVATE_KEY` | `null` | Indica la ruta absoluta del PEM privado en el emisor. |
| `active_kid` | `AUTH_JWT_ACTIVE_KID` | `null` | Selecciona el ID de la clave pública que corresponde a la privada del emisor. |
| `access_ttl` | `AUTH_JWT_ACCESS_TTL` | `300` | Vigencia del acceso, de 1 a 300 segundos. |
| `leeway` | `AUTH_JWT_LEEWAY` | `30` | Tolerancia del reloj, de 0 a 30 segundos. |
| `refresh_ttl` | `AUTH_JWT_REFRESH_TTL` | `2592000` | Vigencia absoluta de la familia, de 1 a 2592000 segundos. |
| `refresh_idle_ttl` | `AUTH_JWT_REFRESH_IDLE_TTL` | `604800` | Vigencia por inactividad, de 1 a 604800 segundos, hasta el plazo absoluto de la familia. |
| `allowed_scopes` | `AUTH_JWT_ALLOWED_SCOPES` | `[]` | Lista hasta 64 nombres con sintaxis OAuth scope-token, de hasta 255 caracteres cada uno. La combinación emitida debe caber en el payload. |
| `connection` | `AUTH_JWT_CONNECTION` | `null` | Usa la conexión SQL predeterminada al omitirla. El emisor y el proveedor nativo de identidad deben compartir conexión. |
| `families_table` | `AUTH_JWT_FAMILIES_TABLE` | `jwt_refresh_families` | Nombre lógico de la tabla de familias de renovación. |
| `refresh_table` | `AUTH_JWT_REFRESH_TABLE` | `jwt_refresh_tokens` | Nombre lógico de la tabla de historial, distinto del de la tabla de familias. |

La plantilla y una entidad `Jwt()` nueva leen el entorno durante el arranque.
Los argumentos explícitos del constructor tienen prioridad para sus campos.
Los campos JWT desconocidos producen un error de configuración. Para desplegar
un cambio de perfil o claves, invalida la caché de bootstrap y reinicia los
procesos. Cada códec utiliza las claves que cargó durante su inicialización.

## Almacenamiento del emisor

Aplica las migraciones de identidad y ejecuta `orionis auth:migrate`.
El emisor habilitado prepara dos tablas en `auth.jwt.connection`.

- **Familias.** Conservan el sujeto, el propietario de autorización, el perfil
  de confianza, los scopes, la huella de contraseña, los plazos y el estado de
  revocación.
- **Historial.** Conserva el digest SHA-256 del secreto, la generación, el
  vencimiento y el instante de consumo. La restricción única sobre familia y
  generación protege la rotación.

Un verificador sin clave privada puede operar sin estas tablas. Si un emisor
encuentra almacenamiento ausente o incompatible, la operación falla. El
motor debe aplicar restricciones únicas. Redshift queda fuera de los motores
admitidos para renovación. Reserva ambos nombres para JWT. `auth:migrate`
crea las tablas ausentes y conserva las existentes sin inspeccionar ni
actualizar sus columnas o restricciones.

Si instalaste el esquema preliminar, mígralo antes de arrancar el nuevo emisor.
Para cada familia, resuelve `subject` mediante el proveedor de identidad,
calcula `profile_key` con el emisor, la audiencia y el ID de cliente exactos,
y `owner_key` con el tipo y el ID de autorización. Usa la codificación canónica
del esquema para calcular ambos digests. Conserva los plazos, el historial de
consumo y las revocaciones. El esquema definitivo admite `scope` nulo para
una credencial sin capacidades. [Tablas y función de digest](../../jwt/storage.py)

En SQL Server, el esquema nuevo usa `NVARCHAR(510)` para `issuer`, `audience`,
`client_id`, `subject`, `owner_type` y `owner_id`. Esto admite hasta 255
caracteres suplementarios en cada campo. Si ya creaste estas columnas como
`VARCHAR(255)`, amplíalas con una migración de la aplicación antes de habilitar
el emisor. La conversión conserva el texto que la base ya almacenó. Si la
página de códigos sustituyó caracteres de una familia, revócala y emite una
nueva desde una sesión autenticada.

## Selección del guard y autorización

En una ruta HTTP API no pública, `.authGuard("jwt")` selecciona el mecanismo que
interpretará la cabecera Bearer. Para exigir una identidad JWT, añade
`AuthenticateJwtMiddleware`. Este ejemplo exige además el permiso de lectura.

```python
from orionis.auth.middleware import (
    AuthenticateJwtMiddleware,
    RequirePermissionMiddleware,
)
from orionis.http import JSONResponse, response
from orionis.support.facades import Route


class CanReadReports(RequirePermissionMiddleware):
    permissions = ("reports.read",)


async def reports() -> JSONResponse:
    return response.json({"reports": []})


Route.get("/reports", reports).authGuard("jwt").middleware(
    AuthenticateJwtMiddleware,
    CanReadReports,
)
```

Para cambiar el valor predeterminado de toda la API, establece
`auth.api_guard="jwt"` o `AUTH_API_GUARD=jwt`. Una ruta puede conservar PAT
con `.authGuard("token")`. Las rutas web utilizan sesión y CSRF. El kernel
rechaza una selección JWT incompatible con el tipo de ruta o con su middleware.
ASGI y RSGI comparten estas reglas.

Los scopes permiten restringir permisos y capacidades de políticas. Un conjunto
vacío no concede ninguna. Una credencial con scopes está sujeta a los permisos
actuales de la identidad. `RequireRoleMiddleware` rechaza credenciales
restringidas. Usa permisos o políticas para proteger esas rutas.

## Emisión, renovación y cierre

Inyecta `IJwtTokenService` desde `orionis.auth.contracts`. Todos sus métodos son
asíncronos. `Route.auth()` deja a la aplicación la definición de los endpoints JWT.

| Método | Operación |
| --- | --- |
| `issue(*, abilities)` | Emite para una sesión con identidad elegible que implementa `IAuthorizable` y tiene el permiso `tokens.create`. Requiere scopes explícitos del catálogo. |
| `refresh(refresh_token)` | Consume el secreto de renovación y devuelve un par sucesor. El cliente puede renovar una vez vencido el acceso. |
| `revokeFamily(refresh_token)` | Revoca la familia de forma idempotente. Acepta también un secreto anterior de la misma familia. |
| `revokeAllFor(identity)` | Revoca las familias actuales del titular en el perfil configurado. Exige sesión y, para operar sobre otro titular, el permiso `tokens.manage`. Devuelve la cantidad revocada. |
| `purgeExpired(*, limit=100)` | Elimina las familias que alcanzaron su vencimiento absoluto y su historial. El límite admite entre 1 y 1.000 familias. Ejecutar como mantenimiento. |

Protege el POST de emisión con sesión, CSRF y `AuthenticateSessionMiddleware`.
Expón ambos secretos únicamente en la respuesta autorizada. Por ejemplo:

```python
from orionis.auth.contracts import IJwtTokenService
from orionis.http import JSONResponse, response


async def issue_access(tokens: IJwtTokenService) -> JSONResponse:
    pair = await tokens.issue(abilities=("reports.read",))
    return response.json(
        {
            "access_token": pair.access_token,
            "refresh_token": pair.refresh_token,
            **pair.toDict(),
        },
        headers={"Cache-Control": "no-store, private", "Pragma": "no-cache"},
    )
```

`JwtTokenPair` expone los dos secretos, `expires_at`, `refresh_expires_at` y
`scope`. Los plazos se expresan en segundos Unix. `repr()` y `toDict()` omiten
los secretos. El serializador JSON HTTP predeterminado rechaza el par incluso
dentro de un diccionario. Usa `pair.toDict()` para los metadatos públicos y
selecciona cada secreto explícitamente en la respuesta autorizada. Si entregas
`expires_in`, calcula la vida restante al responder.

En cada petición protegida, envía un único encabezado
`Authorization: Bearer …`. Los endpoints de renovación y cierre reciben el
secreto en un cuerpo POST validado. Omite `Authorization` en esas peticiones
para que un JWT de acceso vencido no impida procesarlas. Protege el transporte
con TLS, limita la frecuencia y mantén los secretos fuera de URLs y registros.
Este perfil no implementa renovación mediante cookies.

## Rotación y cambios de cuenta

La emisión y la rotación requieren su propia transacción en la conexión JWT.
Una transacción exterior podría revertir la revocación por reutilización o
deshacer la persistencia de una credencial ya entregada. La llamada rechaza
esa situación antes de consumir el secreto.

La rotación reclama el registro vigente con una actualización condicional.
Firma el nuevo acceso y entrega las credenciales cuando la transacción ha
confirmado. **Detectar un secreto consumido revoca la familia antes de lanzar
`JwtRefreshException`.** Dos renovaciones simultáneas pueden producir un único
sucesor, cuya renovación también se pierde cuando se detecta la reutilización.
Serializa las renovaciones en el cliente. Si se pierde la respuesta, puede ser
necesario iniciar sesión de nuevo.

La renovación puede reducir los scopes si cambia el catálogo. El plazo absoluto
y el historial consumido se conservan. El broker nativo de restablecimiento
revoca las familias del perfil en la misma transacción que cambia la contraseña.
La renovación comprueba la huella del hash actual y la elegibilidad del usuario.
Revocar familias existentes permite una emisión nueva autorizada posteriormente.

`Auth.createToken()` y `Auth.revokeCurrentToken()` corresponden a PAT.
`revokeCurrentToken()` lanza `AuthException` al invocarse con una credencial JWT.
`Auth.logout()` cierra la sesión web.

## Verificación y operación

El perfil exige exactamente `iss`, `aud`, `sub`, `ori_type`, `iat`, `nbf`,
`exp`, `jti`, `sid`, `client_id` y `scope`. El proveedor debe poder resolver
`sub` como la representación textual de `getAuthIdentifier()`. El identificador
del propietario de autorización puede ser diferente. `ori_type` se compara con
el tipo de autorización devuelto por la identidad. Elige un tipo estable si el
modelo puede cambiar de módulo.

Usa un identificador de cuenta estable como `sub` y nunca lo reasignes a
otra cuenta, incluso después de eliminar la original. Si el proveedor
reutiliza un correo o nombre de usuario como `sub`, un JWT de acceso aún
vigente podría autenticar a la nueva cuenta del mismo tipo de autorización.
Un identificador único y permanente mantiene el vínculo con el titular original.

La cabecera solo admite `alg`, `typ` y `kid`. El tipo debe ser `at+jwt` o
`application/at+jwt`. El códec rechaza miembros JSON duplicados, base64url no
canónico, tipos incorrectos, extensiones desconocidas, vencimiento ausente y
claves no provisionadas. Exige `nbf == iat`, limita la vida con `access_ttl` y
comprueba `exp` con el reloj de Orionis y la tolerancia configurada. Los límites
son 8.192 bytes para el JWT compacto, 1.024 para la cabecera decodificada y
4.096 para el payload decodificado.

| Resultado HTTP | Situación |
| --- | --- |
| 401 con desafío Bearer | Falta una credencial requerida o el JWT de acceso es inválido. |
| 400 | Cabeceras de autorización ambiguas o secreto de renovación inválido. |
| 403 | La identidad carece de autorización. |
| 503 | El servicio de identidad o el almacenamiento JWT sufren un fallo de base de datos. |

Los errores JWT nativos se entregan en JSON y con `Cache-Control: no-store`.
Conserva estas propiedades si personalizas el manejador de excepciones.
Configura hosts y proxies confiables, cuotas compartidas y TLS en el despliegue.

Para rotar claves, distribuye la nueva pública antes de empezar a firmar con
ella. Conserva la anterior hasta el vencimiento del último JWT asociado más
la tolerancia. Si una clave se compromete, retira la confianza en todos los
procesos. El perfil utiliza claves provisionadas localmente y carece de
descubrimiento JWKS remoto.

La autenticación cubre una petición HTTP. WebSockets, Realtime y streams de larga
duración necesitan revalidación o un límite de vida propio. Evita transportar
un bearer en jobs. Un servicio que omite la comprobación de la identidad y de
la autorización actuales ofrece garantías distintas.

[Buenas prácticas JWT](https://www.rfc-editor.org/rfc/rfc8725.html) ·
[Perfil de acceso](https://www.rfc-editor.org/rfc/rfc9068.html) ·
[Protección de refresh tokens](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14) ·
[Pruebas públicas](../../../../tests/auth/test_jwt.py) ·
[Configuración](configuration.md) · [English](../en/jwt.md)
