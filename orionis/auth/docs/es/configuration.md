# Configuración y almacenamiento de Auth

La sección `auth` del núcleo se representa con la entidad de configuración
tipada `Auth`. Importa esa entidad y sus tipos anidados desde
`orionis.foundation.config.auth`. La fachada operativa `Auth` pertenece a
`orionis.support.facades`.

## Aplicar ajustes durante el arranque

Para la aplicación base, establece las variables de entorno pertinentes o
actualiza su archivo de configuración `config/auth.py`. Las aplicaciones
sin ajustes descubiertos pueden llamar a `app.withConfigAuth(...)` antes de
crear la aplicación. En una carga nueva, la aplicación combina los ajustes
programáticos antes de añadir la configuración descubierta, que tiene
precedencia para los campos que proporciona. Un arranque compilado ya tiene
sus valores. Regenera o invalida ese estado al desplegar un cambio y
reinicia los procesos. Los servicios compartidos leen ciertas opciones al
construirse. Aplica estos cambios al arrancar, porque escribir en
`app.config()` puede dejar guards existentes con los valores anteriores.

`Auth` recibe opciones por nombre. Sus secciones anidadas admiten la entidad
de configuración correspondiente o un diccionario que se convierte en esa
entidad. Los tipos y valores se validan durante la construcción. Este ejemplo
comprueba la entidad sin abrir una conexión ni iniciar una aplicación.

```python
from orionis.foundation.config.auth import Auth, SessionAuth

settings = Auth(
    default=" TOKEN ",
    session=SessionAuth(redirect_to=None),
    tokens={"expiration": 30},
)

assert settings.default == "token"
assert settings.toDict()["tokens"]["expiration"] == 30
assert settings.toDict()["session"]["redirect_to"] is None
```

## Opciones y valores predeterminados

La tabla indica los valores alternativos del núcleo y las diferencias de la
plantilla de aplicación. Las variables de entorno indicadas pueden
reemplazar esos valores.

| Ajuste | Variable de entorno | Valor predeterminado | Significado y validación |
| --- | --- | --- | --- |
| `auth.default` | `AUTH_GUARD` | `session` | Guard de `Auth.guard()` y middleware sin selección fija. Admite session, token o jwt habilitado, normalizados. La web mantiene session; API tiene su propia selección. |
| `auth.api_guard` | `AUTH_API_GUARD` | `token` | Resolver API: token o jwt habilitado. Una ruta API no pública puede sustituirlo con `.authGuard(...)`. |
| `auth.jwt` | `AUTH_JWT_*` | Deshabilitado | Cada campo tiene su propia variable. Consulta los 16 nombres, sus valores predeterminados y los ejemplos dotenv en la [guía de configuración JWT](jwt.md#instalación-y-configuración). |
| `auth.identity.model` | `AUTH_MODEL` | `app.models.user.User` | Ruta punteada no vacía con componentes que sean identificadores válidos. El proveedor comprueba que la clase sea un modelo ORM concreto con `IAuthenticatable`. |
| `auth.identity.username` | `AUTH_USERNAME` | `email` | Campo de usuario no vacío para el mapa de credenciales y la búsqueda ORM del proveedor nativo. |
| `auth.session.key` | `AUTH_SESSION_KEY` | `_auth_identifier` | Clave de sesión no vacía que almacena el identificador autenticado. |
| `auth.session.redirect_to` | `AUTH_REDIRECT_TO` | Núcleo `None`; plantilla `/login` | Cadena con el destino para navegadores invitados elegibles o `None` para HTTP 401. Una cadena vacía también desactiva la redirección en el middleware. |
| `auth.session.home` | `AUTH_HOME` | `/home` | Destino no vacío que usan el controlador de inicio de sesión y las rutas para invitados. |
| `auth.tokens.table` | `AUTH_TOKEN_TABLE` | `personal_access_tokens` | Nombre de tabla no vacío para los tokens de acceso personal. |
| `auth.tokens.expiration` | `AUTH_TOKEN_EXPIRATION` | `None` | Minutos enteros positivos o ausencia de vencimiento predeterminado. Un `expires_at` explícito al emitir indica el vencimiento individual. |
| `auth.tokens.secret_bytes` | `AUTH_TOKEN_SECRET_BYTES` | `40` | Entero entre 32 y 128, ambos incluidos. Controla cuántos bytes aleatorios se usan para generar un secreto nuevo. |
| `auth.passwords.expiration` | `AUTH_PASSWORD_RESET_EXPIRATION` | `60` | Minutos enteros positivos de vigencia del token de restablecimiento. |
| `auth.passwords.throttle` | `AUTH_PASSWORD_RESET_THROTTLE` | `60` | Tiempo mínimo entre emisiones de credenciales para un correo normalizado, en segundos enteros positivos. |
| `auth.passwords.table` | `AUTH_PASSWORD_RESET_TABLE` | `password_reset_tokens` | Nombre de tabla no vacío para el estado de recuperación. |
| `auth.remember.cookie` | `AUTH_REMEMBER_COOKIE` | `orionis_remember` | Nombre no vacío con letras o dígitos ASCII, `_` y `-`. Debe ser distinto del de la cookie de sesión. |
| `auth.remember.lifetime` | `AUTH_REMEMBER_LIFETIME` | `43200` | Minutos enteros positivos de vigencia de la credencial persistente. |
| `auth.remember.secure` | `AUTH_REMEMBER_SECURE` | `True` | Booleano que controla el atributo Secure de la cookie y la emisión por HTTPS. Los prefijos `__Host-` y `__Secure-` requieren `True`. |

El proveedor nativo siempre consulta la contraseña enviada en la clave
`password`. `Authenticatable.AUTH_PASSWORD` es el atributo de clase que
indica la columna del hash. Si cambias `AUTH_USERNAME`, usa el campo
nuevo en tu controlador de inicio de sesión. El formulario y el
controlador incluidos usan `email`. El broker nativo de recuperación
también busca por `email`.

La cookie, el almacén y la vigencia de la sesión normal se configuran en
el subsistema de sesiones. El guard usa los ajustes CSRF de HTTP para
rotar el token al iniciar sesión. El controlador integrado construye los
enlaces de recuperación a partir de `request.baseUrl`. Configura los
hosts de las peticiones y los proxies de confianza desde HTTP.
[Sesiones](../../../session/docs/es/README.md) ·
[Middleware y seguridad de HTTP](../../../http/docs/es/middleware-and-security.md) ·
[Recuperación de cuentas](account-recovery.md)

## Preparar el almacenamiento de autenticación

Para una base de datos nueva, ejecuta desde la raíz de la aplicación las
migraciones, la preparación de Auth y los seeders de la aplicación.

```shell
orionis migrate
orionis auth:migrate
orionis seed
```

Por defecto, `auth:migrate` prepara siete tablas en la conexión SQL predeterminada.
Crea `permissions`, `roles`, `model_has_permissions`, `model_has_roles`
y `role_has_permissions`, además de las tablas configuradas de tokens de
acceso y de restablecimiento. La conexión aplica su prefijo de tablas
configurado y debe hacer cumplir las restricciones de unicidad. Los nombres
de tabla deben ser distintos sin distinguir mayúsculas. El comando devuelve
`0` si termina correctamente o `1` ante errores de conexión o esquema
capturados como excepciones de base de datos.

Las tablas y los registros existentes se conservan. El modelo de identidad,
su migración, los nombres de capacidades, las asignaciones de roles y las
políticas se gestionan en la aplicación. Las migraciones de aplicación
mantienen su propio historial y los seeders se ejecutan por separado. Si
algún almacén usa otra conexión, prepara sus tablas en la conexión que
realmente utilice el servicio. Por ejemplo, el broker nativo de contraseñas
usa la conexión del modelo de identidad cuando se especifica y necesita
allí las tablas de restablecimiento y tokens de acceso.
Un emisor JWT habilitado prepara además dos tablas refresh en
`auth.jwt.connection`. No se almacenan access JWT. Véase [almacenamiento JWT](jwt.md).
[Preparación y actualización de tablas](../../../database/docs/es/migrations-and-seeders.md#preparar-tablas-internas-del-framework) ·
[Implementación de `auth:migrate`](../../../console/commands/auth/migrate.py)

[Índice en español](README.md) · [Tipos de configuración](../../../foundation/config/auth/__init__.py) ·
[Configuración de la aplicación base](../../../../config/auth.py) · [Pruebas de configuración](../../../../tests/auth/test_config.py)
