# Identidad y autenticación en el navegador

Usa el guard de sesión en las peticiones de navegador con sesión y protección
CSRF. Usa el guard de token en las peticiones API con un token de acceso
personal. Ambos resuelven una identidad antes de que el middleware de ruta
pueda exigirla o comprobar su autorización.

## Definir el modelo de identidad

El `IIdentityProvider` nativo carga la clase indicada por
`auth.identity.model` en el primer uso y conserva la clase sin retener una
identidad actual. Lanza `IdentityProviderException` cuando no puede importar
un modelo concreto del ORM de Orionis que implemente `IAuthenticatable`.
El mixin `Authenticatable` implementa virtualmente el contrato y evita el
conflicto de metaclases con el ORM. Añade `Authorizable` si el modelo admite
permisos, roles o tokens de acceso personal.

```python
from typing import ClassVar

from orionis.auth import Authenticatable, Authorizable
from orionis.orm import Boolean, Integer, Model, String


class User(Model, Authenticatable, Authorizable):
    id = Integer().primary().autoIncrement()
    email = String(255).unique()
    password = String(255)
    active = Boolean().default(True)

    casts: ClassVar[dict[str, str]] = {"active": "bool"}
    hidden: ClassVar[list[str]] = ["password"]
```

Coloca el modelo en la aplicación, migra su tabla y configura la ruta
punteada de la clase. `Authenticatable.getAuthIdentifierName()` y
`getAuthIdentifier()` consultan la clave primaria del ORM. El proveedor
nativo adapta identificadores enteros, cadenas y UUID al tipo de columna al
buscarlos. `getAuthPassword()` lee el hash almacenado en la columna que
indica el atributo de clase `AUTH_PASSWORD`, cuyo valor predeterminado es
`"password"`. Guarda hashes de contraseña codificados y excluye de la
serialización la contraseña y cualquier credencial de inicio persistente.
[Configuración](configuration.md) · [Hashing de contraseñas](../../../hashing/docs/es/README.md)

## Iniciar y cerrar una sesión

El kernel HTTP abre la sesión, ejecuta el middleware CSRF y resuelve la
identidad de sesión en las rutas web. En las rutas API resuelve la credencial
Bearer sin abrir una sesión. La resolución de identidad permite que los
invitados continúen. Añade middleware de autenticación a las rutas que exijan
una identidad. [Kernel HTTP](../../../http/kernel.py) · [Ciclo de vida de la sesión](../../../session/docs/es/README.md)

Con el modelo y el almacenamiento preparados, coloca estas definiciones
en un módulo y llama a `register_auth_routes()` desde el archivo de rutas
web registrado. Usa `email` como campo de usuario y proporciona un formulario
en `GET /login` para la redirección al salir. Este ejemplo declara sus propias
rutas. Úsalo donde `Route.auth()` aún no haya registrado las rutas de entrada
y salida. Envía un token CSRF en ambas peticiones POST. El kernel HTTP valida
el esquema antes de invocar el controlador de inicio de sesión e inyecta los
contratos de autenticación.

```python
from orionis.auth.contracts import IAuthenticationContext, IAuthManager
from orionis.auth.middleware import AuthenticateSessionMiddleware, GuestMiddleware
from orionis.http import HttpResponse, response
from orionis.schemas import Schema
from orionis.schemas.constraints import Email, MinLength
from orionis.schemas.fields import Field
from orionis.support.facades import Route


class LoginInput(Schema):
    email: Field[str, Email()]
    password: Field[str, MinLength(1)]


async def login(payload: LoginInput, auth: IAuthManager) -> HttpResponse:
    if not await auth.attempt({"email": payload.email, "password": payload.password}):
        return response.json({"message": "Invalid credentials"}, status_code=401)
    return response.redirect("/home", status_code=303)


async def home(auth_context: IAuthenticationContext) -> HttpResponse:
    return response.json({"id": str(auth_context.identifier())})


async def logout(auth: IAuthManager) -> HttpResponse:
    await auth.logout()
    return response.redirect("/login", status_code=303)


def register_auth_routes() -> None:
    Route.post("/login", login).middleware(GuestMiddleware)
    Route.get("/home", home).middleware(AuthenticateSessionMiddleware)
    Route.post("/logout", logout).middleware(AuthenticateSessionMiddleware)
```

También puedes importar la fachada `Auth` desde `orionis.support.facades`
y esperar las mismas operaciones. Durante el arranque, el proveedor
`AuthProvider` fija la fachada para servir sus métodos de lectura
síncronamente.

- `await Auth.attempt(credentials, remember=False)` valida el campo de usuario
  configurado y la clave `password`. Con el proveedor nativo la contraseña
  debe ser una cadena no vacía de hasta 4096 caracteres. Un fallo de
  credenciales devuelve `False`. El inicio de sesión con contraseña exige
  `active is True`. Usa `remember=True` para inicio persistente cuando el
  modelo lo admita. [Recordarme](account-recovery.md)
- `await Auth.login(identity)` usa una identidad que el código de aplicación
  ya verificó. Omite las comprobaciones de contraseña y estado activo, por
  lo que ese flujo de confianza debe comprobar que la identidad pueda
  iniciar sesión. Requiere una sesión web y una clave de identidad persistida.
  Si cualquiera de los dos métodos tiene éxito, solicita la rotación del ID
  de sesión, regenera el token CSRF, registra la identidad y una huella del
  hash de contraseña, y reemplaza el contexto actual. El gestor de sesiones
  completa la rotación cuando guarda el estado de sesión de la respuesta.
- `await Auth.logout()` sustituye el contexto por uno invitado y elimina
  la cookie de inicio persistente. Al invalidar la sesión, también elimina
  su token CSRF de la petición. A partir de ese momento,
  `request.csrfToken()` devuelve `None`.
  Para revocar un token de acceso usa su propia API.
  [Tokens de acceso personal](personal-access-tokens.md)

Los tres métodos usan el guard de sesión con independencia de `auth.default`
y lanzan `AuthException` sin una petición HTTP activa. El guard nativo
también lanza `AuthException` al entrar sin sesión o sin una clave
persistida. En peticiones web posteriores, el guard vuelve a cargar la
identidad. Si la identidad desapareció, tiene un valor `active` distinto de
`True` o su huella de contraseña ya no coincide, el guard borra los campos
de autenticación de la sesión antes de considerar la credencial persistente.
La restauración admite identidades sin atributo `active`, mientras que el
inicio con contraseña exige el booleano explícito.

## Leer y exigir identidad

Consulta la petición actual con el `IAuthenticationContext` inyectado o con
los métodos síncronos `Auth.context()`, `Auth.user()`, `Auth.identifier()`,
`Auth.check()` y `Auth.guest()`. El contexto expone `identity`,
`isAuthenticated`, `isGuest`, `guard`, las capacidades del token en
`abilities` y `credentialId`. Un invitado puede tener un `guard` tras
la resolución. Espera `context.authorization()` para obtener la
instantánea efectiva. Tras el arranque, una lectura sin contexto de
autenticación enlazado devuelve el estado invitado, como en un comando de
consola.

El ámbito HTTP es propietario del contexto. Un contexto retenido deja de
proporcionar identidad y autorización si se reemplaza, si se cierra su ámbito
o si se consulta desde otro ámbito. Los datos del guard y las capacidades
siguen accesibles. El módulo serializa las transiciones de autenticación en
cada petición y vuelve a comprobar la propiedad del contexto al esperar otras
lecturas de permisos. Lee la identidad donde la necesites y evita retenerla
en servicios compartidos.

| Middleware | Comportamiento |
| --- | --- |
| `ResolveIdentityMiddleware` | Reutiliza un guard ya resuelto. Sin un guard fijo o actual selecciona el predeterminado. Sus subclases de sesión y token fijan el guard. Un middleware no puede cambiar el guard de una petición ya autenticada. |
| `AuthenticateMiddleware` | Exige identidad con las mismas reglas de selección. Las subclases de sesión y token exigen su guard. Un invitado con guard de sesión recibe una redirección 302 solo si hay destino configurado y la petición no solicita JSON ni es AJAX. Los demás rechazos lanzan `AuthenticationException` y el manejador estándar responde HTTP 401. |
| `GuestMiddleware` | Selecciona el guard de sesión y permite el paso a invitados. Redirige navegadores autenticados a `auth.session.home`, salvo que el middleware declare `redirect_to`. Las peticiones JSON/AJAX autenticadas lanzan `AuthorizationException` (HTTP 403 con el manejador estándar). |

El middleware integrado que exige autenticación escribe
`Cache-Control: no-store, private` en las respuestas que devuelve. Usa
[middleware de autorización](authorization.md) si la ruta también exige un
permiso, rol o política.

## Personalizar servicios

El administrador incluido registra por nombre los servicios inyectados
`ISessionGuard`, `TokenGuard` y `JwtGuard`, y lanza `GuardNotFoundException` si se
solicita un guard desconocido. Sustituye la resolución de identidad, el guard
de sesión, el administrador o los repositorios mediante sus enlaces en el
contenedor antes de que se resuelvan los servicios compartidos. Añadir un
nombre a la configuración o enlazar solo el contrato genérico `IGuard`
deja intacto el mapa de guards integrado. El código de aplicación suele usar
la fachada, los contratos y el middleware. [Referencia de API](api-reference.md) ·
[Registro de servicios](../../provider.py)

Para access firmado y refresh rotativo, usa el [perfil JWT](jwt.md) optativo.
Selecciona el resolver API antes del middleware de ruta y conserva el contexto
y la autorización del framework.

[Código del proveedor de identidad](../../identity/provider.py) · [Código del guard de sesión](../../guards/session_guard.py) ·
[Código del contexto](../../context/context.py) · [Código del administrador](../../manager.py)

[Pruebas de identidad y sesión](../../../../tests/auth/test_identity_and_session.py) ·
[Pruebas del ciclo de vida de la petición](../../../../tests/auth/test_context_regressions.py) ·
[Pruebas de integración HTTP](../../../../tests/auth/test_http.py)

[Índice en español](README.md)
