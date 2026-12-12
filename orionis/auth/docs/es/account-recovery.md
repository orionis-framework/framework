# Recordarme, recuperación de contraseñas y verificación por correo

Recordarme restaura el inicio de sesión de un navegador. Un enlace de recuperación
autoriza un cambio de contraseña y uno de verificación activa la cuenta. Cada
flujo tiene su propia credencial y ciclo de vida. [Identidad y sesión](identity-and-session.md) · [Configuración de auth](configuration.md)

## Recordar un navegador

Llama a `await Auth.attempt(credentials, remember=True)` en una petición web
después de validar el formulario. `remember` se pasa solo por nombre y vale
`False` por defecto. Orionis verifica la contraseña y exige `active is True`
antes de emitir la credencial. El proveedor de modelos integrado requiere una
columna anulable `remember_token` en la migración de la identidad. Un
`IIdentityProvider` personalizado puede implementar el método asíncrono opcional
`updateRememberToken(identity, expected, token) -> bool`. La actualización debe
comprobar de forma atómica la credencial esperada y la contraseña actual, y
requerir una identidad activa cuando se escribe una credencial distinta de `None`.

La respuesta web incluye una cookie `HttpOnly` con `SameSite=Lax` y `Path=/`,
y envía el encabezado `Cache-Control: no-store`. Con `auth.remember.secure=True`
(valor predeterminado), la cookie es `Secure`. En este modo, la emisión lanza
`AuthException` ante una petición insegura y se omite la restauración sobre HTTP.
La emisión también lanza `AuthException` si el proveedor no puede persistir
la credencial. La cookie de Recordarme necesita un nombre distinto al de la
cookie de sesión.

El almacenamiento mantiene un resumen de credencial por identidad, vinculado al
hash de contraseña y a su plazo original. Una nueva emisión sustituye la
credencial recordada anterior. Restaurarla rota la credencial de forma atómica y
abre una sesión nueva sin extender el plazo original. El guard rechaza identidades
inexistentes o inactivas, credenciales inválidas o vencidas, cambios de contraseña
y fallos de rotación. Un login válido con `remember=False` o el cierre de una
sesión web autenticada solicitan la revocación de la credencial y expiran la
cookie del navegador. Una sesión existente comprueba la huella de contraseña
guardada y rechaza una identidad cuyo atributo explícito `active` haya dejado de
valer `True`.

## Restablecer contraseñas con `PasswordBroker`

Importa `PasswordBroker` desde `orionis.auth.passwords.broker` y recíbelo mediante
inyección de dependencias en una aplicación inicializada. El broker integrado
resuelve el modelo ORM de identidad configurado, usa sus campos mapeados de
correo y contraseña y depende del `IQueryBuilder` y el `IHashManager` de la
aplicación. Selecciona la conexión del modelo en el gateway inyectado o la conexión
predeterminada de ese gateway. Prepara allí las tablas de recuperación y tokens
personales si el flujo las necesita. `auth:migrate` crea el almacenamiento interno
que falte en la conexión SQL predeterminada. Las migraciones de aplicación
definen la tabla de identidad y sus columnas. [Preparación de almacenamiento](configuration.md)

| Método asíncrono | Resultado |
| --- | --- |
| `issue(email: str) -> tuple[Model, str] \| None` | Devuelve la identidad y el token de entrega única. Devuelve `None` si el correo es desconocido, sigue vigente el intervalo de espera o ganó una emisión concurrente. El llamador se encarga de la entrega privada. |
| `valid(email: str, token: str) -> bool` | Comprueba si el enlace resuelve una identidad en ese momento. El token queda disponible para otras peticiones. |
| `reset(email: str, token: str, password: str) -> Model \| None` | Consume el enlace y devuelve la identidad actualizada al completar la operación. Devuelve `None` para enlaces inválidos u obsoletos o cuando un cambio concurrente impide actualizar la cuenta. El broker aplica hashing a `password`. |

El broker normaliza el correo con `strip().lower()`, persiste un resumen del
token y lo vincula al ID de cuenta y al hash de contraseña actual. Un reemplazo
emitido después del intervalo de espera invalida el enlace anterior. Un registro
consumido conserva su fecha de emisión para el límite de frecuencia. El
vencimiento se mide en minutos y el intervalo por correo en segundos. Usa `valid`
para mostrar el formulario y `reset` para escribir, ya que el enlace puede vencer,
ser consumido o quedar obsoleto entre ambas llamadas. Valida primero los requisitos
de contraseña de la aplicación. Los errores de hashing y de base de datos se
pueden propagar.

Usa este helper en un controlador o servicio de aplicación al tramitar el enlace,
después de validar la contraseña enviada. Recibe el broker inyectado y los
valores validados del formulario.

```python
from orionis.auth.passwords.broker import PasswordBroker


async def reset_password(
    broker: PasswordBroker, email: str, token: str, password: str
) -> bool:
    identity = await broker.reset(email, token, password)
    return identity is not None
```

El broker aplica hashing antes de abrir la transacción. En ella consume el token,
reemplaza de forma condicional el hash anterior de la misma identidad, limpia
`remember_token` si está mapeado y revoca los tokens personales si el modelo
implementa `IAuthorizable`. En un emisor JWT configurado, la misma transacción
revoca las familias de renovación del propietario para ese perfil de confianza.
Los JWT de acceso ya emitidos pueden utilizarse hasta su vencimiento más la
tolerancia configurada. [Ciclo de vida de JWT](jwt.md)

El broker lee la identidad actualizada antes de confirmar y
devuelve el modelo recién cargado con el hash confirmado. Si la identidad cambia
o desaparece durante la transacción, revierte los cambios y devuelve `None`. Las
lecturas y escrituras del reset usan la misma conexión del gateway incluso si
cambia el resolver global del ORM. Las sesiones existentes fallan la verificación
de la huella al resolverse después. El almacenamiento de sesiones conserva su
vencimiento normal para eliminar los registros físicos.

## Registrar las rutas web integradas

Declara `Route.auth()` una sola vez en un archivo de rutas web registrado. El
helper síncrono devuelve `None` y lanza `ValueError` fuera de ese contexto. El
pipeline web añade middleware de sesión y CSRF. Los tres argumentos de controlador
son opcionales, valen `None` por defecto y reemplazan cada familia de rutas por
separado. Conserva los nombres de acciones de la tabla al reemplazar un controlador.

```python
from orionis.support.facades import Route


Route.auth()
```

| Argumento | Rutas, acciones y nombres | Acceso |
| --- | --- | --- |
| `login_controller` | GET `/login` → `index`. POST `/login` → `login` (`login`). POST `/logout` → `logout` (`logout`). | El login requiere un invitado. El cierre requiere una sesión autenticada. |
| `register_controller` | GET `/sign-up` → `index`. POST `/sign-up` → `register` (`register`). GET `/verify-email` → `verifyEmail` (`verify-email`). | El registro requiere un invitado. La verificación admite invitados y sesiones autenticadas. |
| `forgot_password_controller` | GET `/forgot-password` → `index`. POST `/forgot-password` → `sendResetLinkEmail` (`forgot-password`). GET `/reset-password` → `showResetForm` (`password.reset`). POST `/reset-password` → `resetPassword` (`password.update`). | Rutas de invitados. |

### Respuestas y correo de recuperación

El controlador integrado devuelve la misma redirección y confirmación pública
para solicitudes válidas. Después busca la cuenta y envía el enlace en una
tarea de fondo asociada a la respuesta. Tras un restablecimiento válido, redirige
al login y programa el correo de confirmación. Ambos envíos son locales al
proceso. Una interrupción puede impedir la entrega. Consulta la [guía de tareas
en segundo plano](../../../background/docs/es/README.md) para callbacks de
respuesta y la [guía de colas](../../../queues/docs/es/README.md) para trabajo
duradero. Las páginas predeterminadas de recuperación envían `Cache-Control:
no-store`, `Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex, nofollow`.
Mantén CSRF y límites de solicitudes al reemplazar los handlers. Devuelve una
confirmación pública uniforme y excluye contraseñas y tokens de los registros y
datos de formulario guardados para la respuesta siguiente.

### Registro y verificación integrados

El controlador de registro integrado resuelve el modelo ORM de `auth.identity.model`
al registrar o verificar una cuenta. El valor predeterminado es `app.models.user.User`.
Utiliza las migraciones, vistas, hashing y correo de la aplicación. Su transacción se
ejecuta en la conexión del modelo y se revierte ante fallos, cancelación o un veto de persistencia. Los
fallos ordinarios se entregan al runtime de fallos y se muestra un error genérico.
Si `User` usa el marcador `MustVerifyEmail`, el controlador registra la identidad
como inactiva y envía la verificación después de confirmar la transacción. Importa
el marcador desde `orionis.auth`.

El endpoint de verificación descifra el identificador y carga la cuenta. Si aún
no está verificada, asigna `active=True` y `email_verified_at` y muestra el
resultado tras persistir los cambios. También informa si el enlace es inválido
o la cuenta ya está verificada. Un veto del modelo provoca `RuntimeError`. El
flujo activa la cuenta sin iniciar sesión. El enlace integrado carece de plazo
de expiración propio y de registro de credencial de un solo uso. Si la aplicación
necesita alguna de estas propiedades, implementa la regla en su flujo de
verificación.

[API pública](api-reference.md) · [Servicio Recordarme](../../remember.py) · [Broker de contraseñas](../../passwords/broker.py) · [Registro de rutas](../../../http/routes/auth.py) · [Controlador de registro](../../../http/default/controllers/register_controller.py) · [Controlador de recuperación](../../../http/default/controllers/forgot_password_controller.py) · [Pruebas de Recordarme](../../../../tests/auth/test_remember.py) · [Pruebas de recuperación](../../../../tests/auth/test_password_reset.py) · [Pruebas de controladores alternativos](../../../../tests/auth/test_auth_routes.py) · [Páginas HTTP](../../../http/docs/es/default-responses.md)
