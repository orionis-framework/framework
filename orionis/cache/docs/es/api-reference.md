# Referencia de API de `orionis.cache`

En una aplicación inicializada, importa `Cache` desde
`orionis.support.facades` o inyecta `ICacheManager` desde
`orionis.cache.contracts`. `orionis.cache` exporta de forma diferida
`CacheManager`, `CacheRepository` y `FileBasedCache`. Cada reexportación
conserva la identidad de su clase original.

## Seleccionar un almacén

Las firmas omiten el parámetro de instancia.

```text
def __init__(app: IApplication) -> None: ...
def store(name: str | None = None) -> CacheRepository: ...
```

`CacheManager(app)` lee la configuración de caché y la ruta base de la
aplicación. `store()` usa el almacén predeterminado con el nombre omitido o vacío.
Pasa un nombre canónico para elegir `memory`, `file`, `redis`, `memcached`
o `database`. El gestor crea bajo demanda y reutiliza un repositorio por
almacén. `ICacheManager.store()` devuelve el contrato `ICacheRepository`.

El `CacheProvider` diferible registra el gestor como singleton y fija la
fachada al resolverlo. Ejecuta `await Cache.pin()` antes de obtener
un objeto concreto de `Cache.store()` o `Cache.lock()`. La forma
`async with Cache.lock(...)` también puede resolver la fachada al entrar.
Puedes usar `manager = await Cache.resolve()` y llamar al gestor directamente.
Usa `await` con los métodos asíncronos de valores.
[Configuración de almacenes](stores-and-locks.md)

## Construir un repositorio y reemplazar valores

```text
def __init__(backend: Any, prefix: str = "") -> None: ...
async def replace(key: str, value: Any, ttl: float | None = None) -> bool: ...
```

`CacheRepository` envuelve un backend existente. Un `prefix` no vacío
convierte la clave lógica `key` en `prefix:key`. Para un backend propio,
implementa las operaciones asíncronas que use tu repositorio, incluido
`get(..., default=...)` para las lecturas cache-aside y `multi_get()` o
`multi_set()` para los lotes que necesites.

`replace()` está disponible en el repositorio. Por ejemplo, después de
fijar la fachada, usa `await Cache.store("memory").replace(key, value, ttl=30)`.
Utiliza la primitiva de reemplazo del backend o la ruta de comparación
y escritura de aiocache. Devuelve `False` cuando falta la entrada o se
rechaza el reemplazo. Un backend sin ninguna de las rutas admitidas
lanza `CacheStoreException`. Las garantías dependen del almacén.

## Operaciones de valores compartidas

`CacheRepository` y `CacheManager` ofrecen los siguientes métodos. El
gestor incorporado y la fachada los delegan al repositorio predeterminado.
El stub de la fachada anota cada resolver como `Callable[[], object]` para
expresar que se invoca sin argumentos. [Stub de la fachada](../../../support/facades/cache.pyi)

```text
async def get(key: str) -> Any: ...
async def set(key: str, value: Any, ttl: float | None = None) -> bool: ...
async def has(key: str) -> bool: ...
async def delete(key: str) -> bool: ...
async def clear() -> bool: ...
async def getMany(keys: list[str]) -> dict[str, Any]: ...
async def setMany(values: dict[str, Any], ttl: float | None = None) -> bool: ...
async def remember(key: str, ttl: float | None, resolver: Callable) -> Any: ...
async def rememberOnce(
    key: str,
    ttl: float | None,
    resolver: Callable,
    *,
    wait_timeout: float = 10,
    lease: float | None = None,
) -> Any: ...
async def rememberForever(key: str, resolver: Callable) -> Any: ...
async def pull(key: str) -> Any: ...
async def add(key: str, value: Any, ttl: float | None = None) -> bool: ...
async def increment(key: str, amount: int = 1) -> int: ...
async def decrement(key: str, amount: int = 1) -> int: ...
def lock(key: str, timeout: float | None = None) -> CacheLock: ...
```

| Operación | Resultado y alcance |
| --- | --- |
| `get`, `has` | Leen un valor o comprueban que existe una entrada vigente. `get` devuelve `None` ante una ausencia o un `None` guardado. |
| `set`, `add` | `set` sobrescribe. `add` intenta una inserción condicional y traduce un `ValueError` del backend a `False`. El TTL se expresa en segundos. `None` solicita que la entrada no venza. |
| `delete`, `clear` | `delete` indica si se eliminó una entrada. `clear` informa si el vaciado del backend se completó y abarca las claves al margen del prefijo del repositorio. |
| `getMany`, `setMany` | Las lecturas devuelven un diccionario con las claves lógicas solicitadas y `None` para las ausencias. Las escrituras reenvían el TTL común e informan del resultado del backend. La atomicidad depende del almacén. |
| `remember`, `rememberForever` | Devuelven un acierto o invocan un resolver sin argumentos, esperan su resultado si admite `await`, lo guardan y lo devuelven. `rememberForever` usa `ttl=None`. |
| `rememberOnce` | Agrupa ausencias concurrentes de la misma instancia de backend, clave con prefijo y bucle de eventos. `wait_timeout` y `lease`, si se proporciona, deben ser segundos positivos y finitos. La guía de valores explica qué fases limitan. |
| `pull` | Lee y luego elimina. Devuelve `None` ante una ausencia. Son dos operaciones separadas. |
| `increment`, `decrement` | Aplican `amount` o su negación y devuelven el nuevo valor del contador en el backend. El almacén determina qué ocurre ante valores ausentes o incompatibles. |
| `lock` | Devuelve un `CacheLock` para `async with`. Se adquiere al entrar. El almacén determina el efecto de `timeout`, la duración predeterminada del lease y el alcance de la coordinación. |

Un almacén desconocido o sin configuración disponible puede producir
`CacheStoreException`, subclase de `CacheException` en
`orionis.cache.exceptions`. Los errores del backend y de serialización
pueden propagarse directamente. `rememberOnce()` lanza `ValueError` por
esperas o leases inválidos, `RuntimeError` por recursión sobre la misma clave
activa y `TimeoutError` si se agota una fase de admisión. Los bloqueos de
archivo y base de datos también pueden lanzar `TimeoutError` al adquirirse.
[Caché de valores](caching-values.md) · [Garantías de bloqueo](stores-and-locks.md)

## Artefactos derivados de fuentes

`FileBasedCache` usa una interfaz síncrona `get`/`save`/`clear` para un
artefacto. Coincide con el contrato separado `IFileBasedCache`.
`Serializer`, de `orionis.cache.serializer`, usa un formato enriquecido
para artefactos de confianza. Los almacenes de valores usan JSON de msgspec.
[API de artefactos y serialización](source-artifacts.md)

[Índice en español](README.md) · [Contrato del gestor](../../contracts/cache_manager.py) · [Contrato del repositorio](../../contracts/repository.py) · [English](../en/api-reference.md)
