# Permisos, roles y políticas de recursos

Un permiso identifica una capacidad como `posts.publish`. Un rol agrupa
permisos y se asigna a una identidad. Una política decide si esa identidad
puede realizar una operación sobre una clase o instancia. Usa permisos para
proteger capacidades y políticas cuando la decisión también depende del
recurso.

## Preparar y poblar el almacenamiento de autorización

Ejecuta `python -B reactor auth:migrate` en la aplicación para preparar el
almacenamiento de Auth. El comando usa la conexión SQL predeterminada y
requiere que la base de datos aplique restricciones de unicidad. Crea o
reutiliza cinco tablas de autorización, además de las tablas configuradas
para tokens y restablecimiento de contraseña. Conserva las tablas existentes.
Prepara el esquema de identidad antes de asignar privilegios a sus registros.
Puebla los datos mediante un seeder de la aplicación o una operación
administrativa de confianza. [Migraciones y seeders](../../../database/docs/es/migrations-and-seeders.md#preparar-tablas-internas-del-framework) · [Configuración de Auth](configuration.md)

| Tabla | Contenido |
| --- | --- |
| `permissions`, `roles` | Permisos y roles, cada uno con un nombre único. |
| `model_has_permissions`, `model_has_roles` | Permisos directos y membresías, asociados al tipo e identificador del titular. |
| `role_has_permissions` | Permisos concedidos a los roles. |

El seeder de administrador del repositorio contiene datos de ejemplo de la
aplicación. Define tu propio seeder y reglas de aprovisionamiento para los
administradores en un despliegue. Los nombres `admin` y `full_access` tienen
el significado que les asignan las comprobaciones y políticas de la aplicación.
[Seeder de ejemplo](../../../../database/seeders/s0000000001_create_admin_authorization.py)

### `PermissionRegistrar`

Importa `PermissionRegistrar` desde `orionis.auth.authorization.registrar`
y resuélvelo mediante el contenedor, que proporciona `IQueryBuilder`. Este
ejemplo requiere las tablas de Auth y un titular persistido cuyo origen haya
verificado el llamador.

```python
from orionis.auth.authorization.registrar import PermissionRegistrar
from orionis.auth.contracts import IAuthorizable


async def make_editor(registrar: PermissionRegistrar, user: IAuthorizable) -> None:
    await registrar.grantToRole("editor", "posts.publish")
    await registrar.assignRole(user, "editor")
```

Los ocho métodos del registrador son asíncronos.

| Método | Resultado y efecto |
| --- | --- |
| `createPermission(name: str) -> object` | Crea un permiso o devuelve el ID de la fila existente. |
| `createRole(name: str) -> object` | Crea un rol o devuelve el ID de la fila existente. |
| `givePermissionTo(authorizable: IAuthorizable, *permissions: str) -> None` | Concede permisos directos. Crea los nombres de permiso que falten. |
| `revokePermissionFrom(authorizable: IAuthorizable, *permissions: str) -> None` | Retira permisos directos. Omite los nombres desconocidos. |
| `assignRole(authorizable: IAuthorizable, *roles: str) -> None` | Asigna roles. Crea los nombres de rol que falten. |
| `removeRole(authorizable: IAuthorizable, *roles: str) -> None` | Quita roles a esta identidad. Omite los nombres desconocidos. |
| `grantToRole(role: str, *permissions: str) -> None` | Vincula permisos a un rol y crea las filas que falten. |
| `revokeFromRole(role: str, *permissions: str) -> None` | Quita permisos a un rol. Omite los nombres desconocidos. |

Los nombres nuevos de roles y permisos deben ser cadenas no vacías de hasta
255 caracteres, sin espacios al principio ni al final. El mixin `Authorizable`
de `orionis.auth` implementa `IAuthorizable`. Su método
`getAuthorizableId() -> object` usa la clave primaria del ORM o, en su
ausencia, `id`. `getAuthorizableType() -> str` usa `AUTHORIZABLE_TYPE`.
Con el valor predeterminado `None`, el método deriva el tipo de la ruta
cualificada de la clase. Si la clase puede cambiar
de ubicación, elige un tipo estable antes de conceder permisos. Un cambio
del tipo almacenado requiere migrar las asignaciones existentes. El tipo del
titular debe ser una cadena no vacía de hasta 255 caracteres. Se admiten
identificadores enteros, cadenas y `uuid.UUID` cuya representación textual
tenga entre 1 y 255 caracteres. Los nombres o las claves inválidas provocan
`AuthException` al intentar conceder permisos o roles. Los booleanos son
identificadores inválidos.

Las filas nuevas de `permissions` y `roles` reciben el mismo valor en
`created_at` y `updated_at` desde el reloj `DateTime` de la aplicación, usando
`app.timezone`. Esto también se aplica a los nombres creados implícitamente por
`grantToRole`, `assignRole` y `givePermissionTo`. Reutilizar un rol o permiso
no cambia sus fechas ni completa los valores `NULL` existentes. Las tres
tablas de asociación no definen columnas de marcas de tiempo.

Las claves únicas permiten que los intentos repetidos de creación y
asignación converjan en la misma fila. Cada intento de inserción usa su propia
transacción o punto de guardado. Si una escritura falla y se confirma un
duplicado, la operación se completa. Si falla la consulta de confirmación,
el registrador informa ese error al runtime de fallos y propaga la
`QueryException` original. Agrupa las concesiones que deban aplicarse como
una unidad en una transacción del llamador. [Transacciones](../../../database/docs/es/transactions.md)

## Consultar la autorización de una petición

La implementación predeterminada de `IPermissionRepository.loadFor(authorizable)`
lee los roles, los permisos directos y los heredados de roles mediante una
consulta SQL con `UNION`. Devuelve `(permissions, roles)` como dos
`frozenset[str]`. Para una clave de titular inválida devuelve conjuntos
vacíos. El contexto de autenticación carga el snapshot al consultarlo y
coordina a los lectores concurrentes. Un snapshot ya cargado se mantiene
estable en su contexto, incluso tras una escritura del registrador. El
contexto devuelve un snapshot vacío para invitados, cuando falta el
repositorio o cuando se cierra o reemplaza el contexto.
`AuthProvider` vincula `IPermissionRepository` e `IAuthorizer` como servicios
compartidos. La identidad y el snapshot pertenecen al contexto de la
petición. Los métodos de evaluación de `IAuthorizer` reciben ese contexto
como primer argumento. Reemplaza los contratos antes de resolver sus
servicios dependientes.

Usa `from orionis.support.facades import Auth` en una aplicación iniciada o
inyecta `IAuthManager` para invocar los mismos métodos de petición.

| Método | Resultado |
| --- | --- |
| `await Auth.authorization() -> IAuthorizationSnapshot` | Devuelve el snapshot del contexto actual. |
| `await Auth.can(permission: str) -> bool` | Comprueba un permiso por nombre. |
| `await Auth.cannot(permission: str) -> bool` | Niega el resultado de `can`. |
| `await Auth.canAny(permissions: Iterable[str]) -> bool` | Comprueba si se cumple al menos un permiso. Con un iterable vacío devuelve `False`. |
| `await Auth.canAll(permissions: Iterable[str]) -> bool` | Comprueba todos los permisos. En un contexto autenticado, un iterable vacío devuelve `True`. Pasa una colección no vacía para exigir una capacidad. |
| `await Auth.hasRole(role: str) -> bool` | Indica si la identidad tiene asignado un rol. |
| `await Auth.authorize(permission: str) -> None` | Exige un permiso. Un invitado recibe `AuthenticationException`. Una identidad sin el permiso recibe `AuthorizationException`. |

Los predicados `can`, `canAny`, `canAll` y `hasRole` devuelven `False` para
invitados. `AuthorizationSnapshot(permissions, roles, abilities=None)`
recibe iterables de cadenas y los copia a conjuntos de solo lectura.
`permissions` contiene los permisos de la identidad antes de aplicar las
restricciones de la credencial. `can(permission)` comprueba ese conjunto y,
cuando `abilities` está presente, el conjunto de la credencial.
`abilities=None` conserva todos los permisos de la identidad. Una colección
vacía deniega todos los permisos. `hasRole` informa de las asignaciones de
la identidad incluso cuando la credencial está restringida.

```python
from orionis.auth import AuthorizationSnapshot

snapshot = AuthorizationSnapshot(
    permissions={"posts.read", "posts.publish"},
    roles={"editor"},
    abilities={"posts.read"},
)
assert snapshot.can("posts.read")
assert not snapshot.can("posts.publish")
assert snapshot.hasRole("editor")
```

### Proteger una ruta HTTP

Importa estas clases desde `orionis.auth.middleware` y agrega una subclase
con nombre mediante `.middleware(CanPublish)` en un archivo de rutas
registrado. El kernel HTTP predeterminado resuelve la sesión web o el token
de API antes de ejecutar el middleware de ruta. Las clases de autorización
usan ese contexto.

```python
from orionis.auth.middleware import RequirePermissionMiddleware


class CanPublish(RequirePermissionMiddleware):
    permissions = ("posts.publish",)
```

| Middleware | Atributos de clase |
| --- | --- |
| `RequirePermissionMiddleware` | Declara una tupla `permissions` no vacía. `requires_all=True` de forma predeterminada. Usa `False` para exigir cualquiera de los permisos. |
| `RequireRoleMiddleware` | Declara una tupla `roles` no vacía. `requires_all=False` de forma predeterminada. Deniega las credenciales que tengan un conjunto de habilidades. Usa un permiso o una política para credenciales restringidas. |
| `RequirePolicyMiddleware` | Declara `ability` y la clase `resource`. Los valores predeterminados son `""` y `None`. Úsalo para habilidades sobre una clase. |

Una declaración incompleta provoca `AuthConfigurationException`. Para un
invitado se lanza `AuthenticationException`, y para una identidad sin acceso
se lanza `AuthorizationException`. El manejador de fallos HTTP
predeterminado convierte estos dos últimos errores en 401 y 403,
respectivamente. Los errores de resolución de políticas también pueden
propagarse. Usa `AuthenticateSessionMiddleware` antes de estas comprobaciones
si tu ruta web requiere la redirección al inicio de sesión.
[Identidad e inicio de sesión](identity-and-session.md)

## Definir una política de recursos

Registra una clase de política para cada tipo de recurso durante el arranque
de la aplicación. El proveedor de ejemplo resuelve `IAuthorizer` mediante el
contenedor. Agrega `ArticleAuthorization` a la lista de proveedores de la
aplicación y llama a `require_update` desde el controlador de una petición,
después de cargar el artículo y antes de modificarlo.

```python
from dataclasses import dataclass

from orionis.auth import Policy
from orionis.auth.contracts import IAuthenticatable, IAuthorizer
from orionis.container.providers.service_provider import ServiceProvider
from orionis.support.facades import Auth


@dataclass
class Article:
    owner_id: int


class ArticlePolicy(Policy):
    def update(self, identity: IAuthenticatable, article: Article) -> bool:
        return identity.getAuthIdentifier() == article.owner_id


class ArticleAuthorization(ServiceProvider):
    async def boot(self) -> None:
        authorizer = await self.app.make(IAuthorizer)
        authorizer.registerPolicy(Article, ArticlePolicy)


async def require_update(article: Article) -> None:
    await Auth.authorizeResource("update", article)
```

| Método | Resultado |
| --- | --- |
| `Auth.registerPolicy(resource: type, policy: type[IPolicy]) -> None` | Síncrono tras fijar la fachada durante el arranque. Ambos argumentos deben ser clases y la política debe implementar `IPolicy`, o se lanza `TypeError`. Un registro para el mismo recurso reemplaza al anterior. |
| `await Auth.allows(ability: str, resource: object) -> bool` | Evalúa la política sobre una instancia o clase. |
| `await Auth.denies(ability: str, resource: object) -> bool` | Niega el resultado de `allows`. Los errores de resolución se propagan. |
| `await Auth.authorizeResource(ability: str, resource: object) -> None` | Exige que la política permita la operación, con las mismas excepciones que `authorize` para invitados y accesos denegados. |

El registro resuelve la clase de recurso registrada más específica según el
orden de resolución de métodos. La caché de coincidencias y ausencias usa
claves débiles para los recursos. Los registros explícitos conservan sus
clases y cada registro vacía la caché. Cada evaluación construye una nueva
política en el ámbito del contenedor del llamador, donde puede recibir
dependencias en su constructor.

El evaluador exige una identidad y un nombre de habilidad público. Si la
credencial está restringida, exige también la habilidad exacta en el
conjunto de la credencial. Estas comprobaciones preceden a la búsqueda de
política y al hook. `before(identity, ability)` es asíncrono y devuelve
`True` para permitir, `False` para denegar o `None` para llamar al método con
`(identity, resource)`. El método puede ser síncrono o asíncrono y debe
devolver `True` para conceder acceso. Un cambio de identidad durante la
evaluación invalida una decisión positiva. `PolicyNotFoundException` indica
la ausencia de una política o de un método invocable cuando se llega a
resolverlo. Para autorizar una habilidad de clase como `create`, pasa la
clase o configúrala en `RequirePolicyMiddleware`.

[Índice en español](README.md) · [Habilidades de tokens](personal-access-tokens.md) · [Registrador](../../authorization/registrar.py) · [Autorizador](../../authorization/authorizer.py) · [Pruebas de snapshots](../../../../tests/auth/test_snapshot.py) · [Pruebas de permisos](../../../../tests/auth/test_permissions.py) · [Pruebas de políticas](../../../../tests/auth/test_authorizer.py)
