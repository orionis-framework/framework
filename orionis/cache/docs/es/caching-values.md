# Guardar y regenerar valores

Usa la caché para datos regenerables. Conserva el registro autoritativo en
almacenamiento persistente y define las claves, la vigencia y la invalidación
según cuánto retraso admita el resultado almacenado.

## Usar un repositorio directamente

Este ejemplo autónomo usa el almacén de memoria integrado y Python 3.14 o
posterior. Puedes ejecutarlo sin iniciar una aplicación Orionis ni contactar
con un servicio. El ejemplo crea el backend y por eso se encarga de cerrarlo.

```python
import asyncio
from datetime import date

from orionis.cache import CacheRepository
from orionis.cache.stores.memory import build


async def main() -> None:
    backend = build()
    cache = CacheRepository(backend, prefix="docs")
    try:
        assert await cache.setMany(
            {"report": (date(2025, 4, 1), 4), "empty": None}, ttl=30
        )
        assert await cache.getMany(["report", "empty", "missing"]) == {
            "report": ["2025-04-01", 4],
            "empty": None,
            "missing": None,
        }
        assert await cache.has("empty")
        assert not await cache.has("missing")

        assert await cache.add("ticket", "ready")
        assert not await cache.add("ticket", "duplicate")
        assert await cache.replace("ticket", "claimed", ttl=30)
        assert await cache.pull("ticket") == "claimed"
        assert not await cache.has("ticket")
        assert await cache.increment("hits") == 1
    finally:
        await backend.close()


asyncio.run(main())
```

El repositorio pasa la clave `docs:report` al backend. La aplicación usa
`"report"`, también en el diccionario que devuelve `getMany()`.

## Seleccionar un almacén en la aplicación

`CacheProvider` es diferido. Vincula `ICacheManager` a una instancia única de
`CacheManager` y fija la fachada `Cache` cuando inicia el proveedor. Las
operaciones asíncronas de la fachada, como `await Cache.get(key)`, pueden
resolver el servicio bajo demanda. Antes de usar el método síncrono `store()`
en la fachada, fíjala como en este ejemplo. También puedes usar
`manager = await Cache.resolve()` y llamar a `manager.store("memory")`.
Un controlador o servicio puede recibir `ICacheManager` del contenedor.

```python
from orionis.support.facades import Cache


async def featured_products() -> list[str]:
    await Cache.pin()
    cache = Cache.store("memory")

    async def load() -> list[str]:
        return ["desk", "lamp"]

    return await cache.remember("catalog:featured:v1", 60, load)
```

Ejecuta `featured_products()` dentro de una aplicación iniciada. El productor
devuelve datos de ejemplo. Puedes sustituirlo por una lectura asíncrona de
la fuente que abastece el catálogo. El ejemplo usa un almacén por nombre
para evitar servicios de red y escrituras en disco.

Las operaciones del gestor, como `get()` y `remember()`, usan el almacén
predeterminado. `store()` elige ese mismo almacén y `store(name)` selecciona
uno de los integrados por nombre. El gestor lee el almacén predeterminado y
el prefijo al construirse. Crea un repositorio por almacén en el primer
acceso. El framework usa `file` salvo que `CACHE_STORE` indique otro valor.
El valor supletorio de `CACHE_PREFIX` es vacío en la configuración
distribuida y `orionis` en la entidad base.
[Almacenes y configuración](stores-and-locks.md)

## Entender las lecturas, las escrituras y el vencimiento

| Operación | Comportamiento |
| --- | --- |
| `get`, `has`, `getMany` | Una clave ausente y un `None` almacenado se leen como `None` mediante `get` o una lectura por lotes. `has` comprueba si hay una entrada vigente. Una comprobación y su lectura posterior pueden intercalarse con otro acceso. |
| `set`, `setMany` | Sobrescriben valores. Una escritura por lotes pasa un TTL a la operación múltiple del backend. Las garantías de transacción dependen del almacén. |
| `add`, `replace` | `add` crea una entrada solo si la clave está ausente y convierte un `ValueError` del backend en `False`. Los almacenes integrados usan ese error para indicar un conflicto. `replace` opera en el repositorio y solo actualiza una entrada vigente mediante una primitiva del backend o una comparación y escritura de aiocache. |
| `increment`, `decrement` | Transmiten un delta entero y devuelven el valor resultante. El tratamiento de claves ausentes, valores no enteros y vencimientos depende del almacén. |
| `pull`, `delete` | `pull` lee y después elimina. Dos consumidores concurrentes pueden leer el mismo valor. `delete` elimina una clave e indica si se borró. |

El almacén de base de datos lee hasta 500 claves por lote y vuelve a
comprobar la caducidad antes de eliminar filas vencidas. Las coincidencias
exactas requieren una lectura. Si la base de datos considera equivalentes
dos claves distintas, el almacén resuelve esas coincidencias con un máximo
de dos lecturas adicionales por lote.

En SQLite y PostgreSQL, `setMany` inserta o actualiza hasta 300 entradas
por sentencia fuera de una transacción explícita. Con otros motores o dentro
de una transacción explícita, escribe cada entrada en orden. Si una clave
se repite, prevalece su último valor. Si una fila infringe una restricción,
Orionis reintenta el lote rechazado en orden. Las escrituras anteriores pueden
persistir tras un fallo. Usa una transacción explícita para revertir toda
la operación en caso de error.

En archivos, `add`
verifica y reemplaza las entradas vencidas o mal formadas bajo un mismo
bloqueo. Un error de entrada o salida durante la lectura impide la escritura.

Los argumentos TTL se expresan en segundos. Con la configuración
predeterminada de los almacenes integrados, `None` solicita una entrada sin
vencimiento. Usa un TTL positivo para limitar la vigencia y comprueba si el
almacén acepta fracciones de segundo. La caducidad de una entrada es
independiente del tiempo de espera y de la vigencia de un bloqueo.

Incluye en la clave los datos que cambian el resultado, como el inquilino,
la entidad, el idioma o la versión del formato. El prefijo establece una
convención de nombres. Comprueba el acceso antes de servir datos
protegidos. Tras confirmar la escritura en la fuente, elimina las claves
afectadas o conserva un TTL que tolere la antigüedad resultante. El
repositorio delega `clear()` al backend completo configurado y prescinde
de su propio prefijo para esa operación. Usa `delete()` para invalidar una
clave concreta.

## Elegir un formato de serialización

Los almacenes de valores integrados usan JSON con msgspec. Para memoria,
Redis y Memcached se aplica `MsgspecSerializer`. Los almacenes de archivo
y base de datos codifican los valores directamente con msgspec. Prefiere
datos con estructura JSON. El primer ejemplo recupera una tupla como lista
y una fecha como texto ISO. Codifica explícitamente los tipos de negocio
cuando el llamador necesite una representación estable. El `Serializer`
enriquecido de los artefactos derivados de fuentes usa otro formato.
[Artefactos derivados de fuentes](source-artifacts.md)

## Resolver valores cuando falta una entrada

`remember(key, ttl, resolver)` aplica el patrón de carga bajo demanda.
Consulta la caché, invoca un productor sin argumentos cuando falta la clave,
espera el resultado si es awaitable e intenta almacenarlo antes de
devolverlo. Los productores síncronos se ejecutan en el bucle del
llamador. Si hacen trabajo bloqueante, usa un productor asíncrono que lo
delegue a un ejecutor. `rememberForever()` aplica el mismo procedimiento
con `ttl=None`.

En este flujo, los almacenes integrados distinguen el `None` almacenado de
una clave ausente. Si usas un backend propio, conserva esa distinción
mediante el valor predeterminado de lectura o la representación
serializada. Varias llamadas concurrentes a `remember()` pueden ejecutar
el productor para la misma ausencia.

### Compartir resoluciones simultáneas

`rememberOnce(key, ttl, resolver, wait_timeout=10, lease=None)` coordina
ausencias simultáneas en el mismo bucle, instancia de backend y clave
completa con prefijo. Los solicitantes pueden compartir un resultado
`None`. El registro débil solo conserva el resultado terminado mientras
haya solicitantes concurrentes que lo retengan. Las lecturas siguientes
usan la vigencia y la serialización normales del backend. Si el productor
falla o se cancela, deja paso a otro solicitante que pueda reintentar.
La recursión para la misma clave lanza `RuntimeError` mientras esté activa
la resolución original. Un contexto hijo heredado puede volver a resolver
cuando termina ese productor.

```python
import asyncio

from orionis.cache import CacheRepository
from orionis.cache.stores.memory import build


async def main() -> None:
    backend = build()
    cache = CacheRepository(backend)
    calls = 0

    async def find_banner() -> None:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)  # Simulate an asynchronous lookup.
        return None

    try:
        results = await asyncio.gather(
            cache.rememberOnce("banner:en:v1", 30, find_banner),
            cache.rememberOnce("banner:en:v1", 30, find_banner),
        )
        assert results == [None, None]
        assert calls == 1
        assert await cache.has("banner:en:v1")
    finally:
        await backend.close()


asyncio.run(main())
```

`wait_timeout` y, si se proporciona, `lease` deben ser positivos y finitos.
El tiempo de espera limita la entrada local y, con un lease de Redis, cada
fase de entrada o limpieza. El productor y las operaciones habituales de
E/S conservan sus propios plazos. Si se proporciona un lease, se adquiere
la coordinación del backend y se vuelve a consultar la caché antes de
ejecutar el productor. Si la duplicación tiene consecuencias, usa trabajo
idempotente. Para solicitar exclusión explícita, adquiere `lock()` y vuelve
a consultar el valor dentro del bloqueo.
[Bloqueos y leases según el almacén](stores-and-locks.md)

## Decidir cómo tratar los errores

El productor, la conexión, la serialización y las operaciones del backend
pueden propagar errores. El repositorio carece de sustitución automática
de almacén y de reintento del productor. El almacén de archivos reporta
errores de lectura o de decodificación mediante el runtime de fallos activo
y devuelve un resultado ausente. El almacén de base de datos reporta JSON
dañado y devuelve `None` para la fila existente. En ese caso `has()` sigue
detectando una fila vigente y `remember()` la considera presente hasta
borrarla o hasta que caduque. Decide en la aplicación si consultar la fuente
o propagar el error.

[Índice](README.md) · [Referencia de API](api-reference.md) · [ORM](../../../orm/docs/es/README.md) · [Ciclo de vida de la aplicación](../../../foundation/docs/es/README.md)
