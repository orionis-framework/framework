# Facades, fechas y utilidades del runtime

[Manual](README.md) · [English](../en/facades-and-runtime-utilities.md)

## Conceptos principales

### Fachadas

Una fachada es un proxy a nivel de clase hacia un objeto resuelto por el contenedor de servicios de Orionis. Las importaciones son diferidas, por lo que importar `orionis.support.facades` no carga ansiosamente todos los subsistemas. Las implementaciones de runtime son deliberadamente pequeñas, mientras los archivos `.pyi` adyacentes exponen la API delegada a verificadores de tipos y editores.

La mayoría de las fachadas operan en todo el proceso. `Session` sigue el ámbito activo de petición o ejecución. `Inertia` requiere una petición activa a una página de Inertia. No conserves servicios de petición resueltos entre ámbitos.

Para un servicio diferido usa `manager = await Storage.resolve()` antes de
llamar selectores síncronos del gestor, o `await Storage.pin()` antes de
invocarlos en la fachada. Importar la clase no resuelve el servicio ni lo
inicializa. En cambio, `await Session.resolve()` requiere un ámbito activo
con sesión vinculada y lanza `RuntimeError` si no existe. Consulta las
[fachadas del contenedor](../../../container/docs/es/providers-and-facades.md).

## API pública

### Fachadas

Importa las fachadas desde `orionis.support.facades`:

| Fachada | Área de servicio |
| --- | --- |
| `Application` | Contenedor y ciclo de vida de la aplicación. |
| `Auth` | Gestor de autenticación. |
| `Cache` | Almacenes y operaciones de caché. |
| `Catch` | Servicio de reporte de excepciones. |
| `Crypt` | Cifrado y descifrado. |
| `DateTime` | Utilidades autónomas de fecha, zona horaria, duración e intervalo. |
| `Debug` | Servicio de diagnóstico en consola/HTTP; consulta las [firmas de la fachada](../../facades/debug.pyi). |
| `DB` | Constructor de consultas de base de datos. |
| `Hash` | Hash de contraseñas y valores. |
| `Http` | Cliente HTTP saliente, no la petición entrante. Consulta la [guía del cliente](../../../http/docs/es/http-client.md). |
| `Inertia` | [Renderizar páginas, enviar mensajes flash y redirigir](../../../inertia/docs/es/README.md#usar-la-fachada-inertia) durante la petición actual. |
| `Lang` | Traducción. |
| `Log` | Registro estructurado. |
| `Mail` | Construcción y entrega de correo. |
| `Mcp` | Registro de servidores MCP y notificaciones. |
| `Queue` | Despacho, conexiones, workers y trabajos fallidos de colas. |
| `Reactor` | Ejecución de comandos de consola. |
| `Realtime` | Clientes de hubs y conexiones en tiempo real. |
| `Route` | Enrutamiento HTTP, WebSocket, MCP y de vistas. |
| `Schedule` | Comandos y callbacks programados. |
| `Schema` | Operaciones de esquema de base de datos. |
| `Session` | Estado de sesión local al ámbito. |
| `Storage` | Discos configurados del sistema de archivos. |
| `Test` | Motor de pruebas del framework. |
| `View` | Fábrica y renderizado de vistas. |

Salvo `DateTime`, estas clases obtienen su destino del contenedor. Consulta la documentación del módulo propietario para el contrato delegado completo.

### Utilidades autónomas: importaciones y retornos

| Importar desde | API |
| --- | --- |
| `orionis.support.helpers` | `ternary(condition, if_true, if_false)` devuelve `if_true` si la condición es verdadera e `if_false` en caso contrario. Python evalúa ambos argumentos antes de la llamada. Usa `a if condition else b` para evaluar solo la rama elegida. |
| `orionis.support.performance` | `PerformanceCounter()`. `start()`/`stop()` y `await astart()`/`await astop()` devuelven el contador. `elapsedTime()` y `getSeconds()` devuelven segundos como `float`; `getMicroseconds()`, `getMilliseconds()` y `getMinutes()` convierten unidades. `restart()`/`arestart()` inician otro intervalo. |
| `orionis.support.system` | `Workers.calculate() -> int` devuelve al menos uno, limitado por las CPU disponibles para el proceso y la RAM total dividida por el presupuesto en bytes. `setRamPerWorker(ram_per_worker)` recibe GiB y devuelve `None`; no inicia procesos. |
| `orionis.support.formatter.serializer` | `Parser.exception(exception)` devuelve un `ExceptionParser`. `toDict()` devuelve un diccionario en caché con `error_type`, `error_message`, `error_code` y `stack_trace` (primero el frame más reciente). Puede incluir rutas, código y texto de excepciones; no lo expongas como respuesta pública. |
| `orionis.support.patterns.final` / `orionis.support.patterns.singleton` | Usa `Final` / `Singleton` como metaclases (`class Resource(metaclass=Singleton)`). `Final` impide heredar, **no** modificar la instancia. El singleton es por clase concreta y proceso, no por petición. |
| `orionis.support.inspirational` | `Inspire(quotes=None).random()` selecciona un mapping `{"quote": ..., "author": ...}`; `printQuote(console)` lo escribe en la consola suministrada y devuelve `None`. |

Para datos consulta [colecciones](collections-and-strings.md) y
[entidades](entities-and-structures.md). Para delegar trabajo bloqueante
usa [concurrencia acotada](concurrency.md), no `Workers.calculate()`.

## Ejemplos

### Medir una operación

```python
from orionis.support.performance import PerformanceCounter

with PerformanceCounter() as counter:
    total = sum(range(100))

assert total == 4950
assert counter.getSeconds() >= 0
assert counter.getMilliseconds() >= 0
```

### Trabajar con fechas sin inicializar el contenedor

```python
from orionis.support.facades import DateTime

instant = DateTime.parse("2026-10-06T12:30:00Z", tz="UTC")
later = DateTime.addDays(instant, 2)

assert instant.timezone_name == "UTC"
assert later.to_date_string() == "2026-10-08"
assert DateTime.diffInDays(instant, later) == 2
```

### Invocar una fachada respaldada por el contenedor

```python
from orionis.support.facades import Cache, Log, Storage


async def completed_import() -> None:
    storage = await Storage.resolve()
    cache = await Cache.resolve()
    logger = await Log.resolve()
    await storage.disk("local").put("imports/customers.txt", b"done")
    await cache.set("imports:last", "customers.csv", ttl=300)
    logger.info("Import completed")
```

Ejecuta este ejemplo en una aplicación iniciada con disco y caché **de
pruebas** escribibles. Los tres efectos son independientes, no una transacción.

## Configuración

Los destinos de las fachadas se configuran en sus módulos propietarios y se resuelven desde el contenedor Orionis actual. `DateTime` recibe la zona horaria y el idioma de la aplicación mediante su cargador interno durante el arranque; los argumentos `tz` explícitos sustituyen ese valor para operaciones individuales.

`Workers` usa por defecto 0,5 GiB por worker. `setRamPerWorker()` cambia un presupuesto de clase para todo el proceso. `Inspire` admite una lista personalizada de mapeos con las claves obligatorias `quote` y `author`. Los demás tipos auxiliares no requieren configuración global.

`DateTime.formatLocal()` convierte las fechas proporcionadas, incluidos valores Pendulum, a la zona configurada y las formatea con el locale configurado. `today()`, `tomorrow()` y `yesterday()` devuelven valores `DateTime` de Pendulum a medianoche. `isToday()` compara las fechas en la zona configurada, también cuando la entrada usa otro desplazamiento horario.

`parse()`, `fromFormat()`, `fromDatetime()` y `convertToLocal()` interpretan las entradas sin desplazamiento en la zona solicitada o configurada. Si la entrada incluye un desplazamiento, la conversión preserva el instante. Por ejemplo, en `America/Bogota`, `2026-01-15T00:30` corresponde al 15 de enero a las 00:30 y `2026-01-15T00:30Z` al 14 de enero a las 19:30. Los métodos `startOf` y `endOf` y sus variantes de día, semana, mes y año calculan el límite en la zona solicitada o configurada, también al recibir una fecha explícita. El texto sin desplazamiento selecciona la primera ocurrencia de una hora repetida. Un objeto datetime de Python puede seleccionar la segunda con `fold=1`.

`Inspire` conserva por referencia la lista no vacía de citas proporcionada. Sus modificaciones posteriores afectan a la selección; si queda vacía, `random()` devuelve la cita de respaldo. El llamador debe mantener válidas las entradas añadidas después de construir el servicio.

`DateTime.local()` y las operaciones de calendario usan `app.timezone`. En `America/New_York`, la hora local `2024-03-10 02:30` cae en el salto de primavera. Con `fold=0` se normaliza a `01:30-05:00` y con `fold=1` a `03:30-04:00`. Un instante con desplazamiento explícito conserva su identidad al convertirlo.

## Integración con Orionis

Usa fachadas en límites de aplicación —controladores, comandos, trabajos, listeners y proveedores— donde resulte útil acceder concisamente a un servicio configurado. Prefiere inyección por constructor dentro de servicios de dominio reutilizables cuando importen las dependencias explícitas y las pruebas aisladas.

El paquete diferido de fachadas evita importar todos los subsistemas al arrancar. Los stubs de tipos conservan la finalización estática alineada con los contratos reales de gestores. `BaseEntity`, `Collection` y `Stringable` también se usan en Orionis para ofrecer serialización y operaciones fluidas de valores coherentes.

## Errores y casos límite

- Una fachada respaldada por servicios falla si su binding no está disponible o no existe un ámbito requerido activo.
- `DotDict.missing` devuelve `None`; usa comprobación de pertenencia cuando `None` sea un valor almacenado significativo.
- `StdClass` rechaza nombres dunder y nombres que colisionan con su API de clase.
- `Collection.chunk()` y `forPage()` rechazan tamaños no positivos; las operaciones con callbacks exigen objetos invocables.
- `FreezeThaw` transforma diccionarios, listas y tuplas; conserva los proxies de mapeo existentes. Los demás objetos contenidos no se copian profundamente. Los ciclos formados solo por secuencias producen `ValueError`.
- `PerformanceCounter` impide leer antes de completar una medición y mezclar métodos de inicio/parada síncronos y asíncronos.
- `Final` rechaza la herencia al crear la clase. `Singleton` ignora argumentos del constructor después de existir la primera instancia.
- Las zonas horarias configuradas inválidas producen `ValueError`. Rechazar un locale conserva el locale configurado anterior. Las entradas de fecha incompatibles producen errores de validación de `DateTime`/`pendulum`.
- `Workers.setRamPerWorker()` exige un valor finito, positivo y suficiente para representar al menos un byte.

## Rendimiento y concurrencia

Las importaciones de fachadas y sus exportaciones raíz son diferidas y cacheadas. `BaseEntity` cachea metadatos normalizados de campos por clase de entidad. `ExceptionParser` analiza una vez y devuelve su diccionario cacheado en llamadas posteriores. `DateTime` cachea instancias de `ZoneInfo` hasta que cambia su zona horaria.

`Singleton` protege la primera construcción con un `threading.Lock` por clase; su método asíncrono usa la misma ruta de construcción. Los constructores se ejecutan síncronamente, por lo que deben realizar trabajo breve. La construcción recursiva del mismo singleton produce `RuntimeError`; un constructor que falla puede reintentarse. `FreezeThaw` usa recorrido iterativo para evitar límites de recursión. `Workers` cachea CPU y RAM total al importar el módulo, por lo que los cálculos posteriores usan aritmética entera de tiempo constante.

`Collection` y los auxiliares mutables no están sincronizados. No mutues una misma instancia de forma concurrente sin coordinación en la aplicación.

## Compatibilidad

El módulo sigue el requisito del repositorio de Python 3.14+. Los nombres públicos usan la convención camelCase de Orionis. Los archivos `.pyi` de fachadas forman parte del contrato para desarrolladores y deben permanecer sincronizados con sus interfaces de runtime. Los tokens de formato enviados a `DateTime.fromFormat()` siguen las convenciones de Pendulum, distintas de las de `datetime.strptime()`.

## Estructura del módulo

| Ruta | Responsabilidad |
| --- | --- |
| `entities/` | Serialización y metadatos de campos de `BaseEntity` para dataclasses. |
| `facades/` | Proxies diferidos de servicios y contratos públicos `.pyi`. |
| `formatter/` | Conversión de excepciones a diccionarios. |
| `helpers/` | Funciones autónomas agrupadas por propósito, como `ternary` en `conditionals.py`. |
| `inspirational/` | Proveedor y catálogo de citas. |
| `patterns/final/` | Metaclase `Final`. |
| `patterns/singleton/` | Metaclase `Singleton` segura entre hilos. |
| `performance/` | `PerformanceCounter` síncrono/asíncrono. |
| `structures/` | Conversiones recursivas `FreezeThaw`. |
| `system/` | Cálculo de workers según CPU/RAM. |
| `concurrency.py` | Pools de hilos acotados, delegación de callbacks y helpers de cancelación. |
| `types/` | `Collection`, `DotDict`, `StdClass`, `Stringable` y `MISSING`. |

## Fuentes y siguientes pasos

[__init__.py](../../facades/__init__.py) · [datetime.py](../../facades/datetime.py) · [counter.py](../../performance/counter.py) · [workers.py](../../system/workers.py)

[Volver al índice del módulo](README.md).
