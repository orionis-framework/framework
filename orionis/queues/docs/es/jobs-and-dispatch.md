# Escribir y enviar jobs

[Colas](README.md) · [Referencia de API](api-reference.md) · [English](../en/jobs-and-dispatch.md)

## Declarar una clase importable

Los workers descubren jobs en la ruta `app_jobs`, normalmente `app/jobs`. Mantén la clase a nivel de módulo: la identidad persistida es `module:qualname`, que debe seguir disponible cuando otro proceso consuma el mensaje.

```python
from orionis.logging.contracts.logger import ILogger
from orionis.queues import BaseJob


class GenerateReport(BaseJob):
    __slots__ = ("report_id",)
    report_id: str
    tries = 3
    timeout = 30.0
    backoff = (1.0, 5.0)

    def __init__(self, report_id: str) -> None:
        self.report_id = report_id

    async def handle(self, logger: ILogger) -> None:
        logger.info(f"Report requested: {self.report_id}")


job = GenerateReport("report-42")
assert job.report_id == "report-42"
```

El ejemplo solo construye un job; el logger se resuelve al ejecutarlo.
`orionis make:job reports/generate_report` genera un job en `app_jobs`.
Para cambiar la ruta usa `app.withConfigPaths(app_jobs=...)` antes de crear
la aplicación, no una opción `queue.jobs`. Durante el arranque se descubren
clases concretas definidas en módulos de ese directorio, no las que solo se
importan allí. Cada ejecución abre un ámbito, registra `JobContext` e invoca
`handle` mediante el contenedor. Mantén disponibles en runtime las anotaciones
inyectables. Guarda IDs, no clientes, peticiones ni modelos activos.

## Estado persistido y seguridad

El serializer recoge slots públicos y anotaciones que no sean `ClassVar` a lo largo de la jerarquía. Reserva `tries`, `timeout`, `retry_after` y `backoff` para la política de clase. Se admiten strings, bytes, enteros, floats finitos, booleanos, `None` y listas/tuplas/diccionarios anidados con claves string. Objetos arbitrarios, atributos privados o estado de instancia no declarado son rechazados.

Las anotaciones pospuestas, incluido `from __future__ import annotations`, se evalúan en el módulo que define la clase registrada. Las declaraciones `ClassVar` siguen siendo política de clase y no campos del payload; las anotaciones persistentes resueltas conservan la validación estricta de tipos. Se evalúan declaraciones confiables de la aplicación, no nombres de tipos suministrados por un mensaje.

MessagePack conserva tuplas mediante una extensión. Usa los contenedores
integrados, no sus subclases. El serializador limita a 1 MiB tanto el estado
codificado **como el mensaje JSON exterior**. Este incluye los bytes
codificados y los metadatos: que el estado quepa no garantiza que quepa el
mensaje. No excedas 32 niveles contando el diccionario de estado; para datos
grandes, envía una clave. SQL y Redis codifican el mensaje exterior al enviarlo;
sus workers comprueban su tamaño al decodificarlo. Recibir un ID de envío no
demuestra que se haya superado esa comprobación.
Al decodificar, los campos deben coincidir exactamente
con la clase registrada. Se restauran sin ejecutar `__init__` ni importar
clases indicadas por el mensaje. No dependas de efectos del constructor al
ejecutar el job.

Puedes verificar el round trip sin ejecutar trabajo:

```python
from orionis.queues.serializer import JobSerializer

serializer = JobSerializer()
serializer.register(GenerateReport)
identity, payload = serializer.encode(job)
restored = serializer.decode(identity, payload)
assert isinstance(restored, GenerateReport)
assert restored.report_id == "report-42"
```

El provider descubre clases durante boot; el manager también registra el tipo al enviar. Esa inscripción en el productor no reemplaza el descubrimiento del consumidor. Renombrar/mover una clase puede dejar mensajes pendientes con identidad desconocida; conserva compatibilidad o drena/migra esos mensajes durante el despliegue.

## Enviar y seleccionar destino

En una aplicación inicializada con el job instalado en su módulo y la conexión
de colas `database` configurada:

```python
from orionis.support.facades import Queue


async def enqueue_report() -> str:
    return await (
        Queue.dispatch(GenerateReport("report-42"))
        .onConnection("database")
        .onQueue("reports")
        .delay(5.0)
    )
```

La conexión selecciona backend/almacén; la cola es un canal lógico dentro de esa conexión; el delay está en segundos. Sin selección se usan defaults. Un delay cero significa disponible inmediatamente, no ejecución inline salvo en `sync`. Ese driver rechaza delay no cero.

Cada llamada a `dispatch` crea un nuevo `PendingDispatch`. Descartarlo sin
`await` no envía nada. Esperar dos veces el mismo `PendingDispatch` comparte
el resultado de un solo envío. Define las opciones antes del primer `await`
y mantén el job sin cambios mientras se envía.

Este ejemplo verifica el protocolo sin backend:

```python
import asyncio
from orionis.queues import PendingDispatch


async def prove_dispatch() -> None:
    calls = []

    async def submit(job, connection, queue, delay):
        calls.append((connection, queue, delay))
        return "job-1"

    pending = PendingDispatch(submit, GenerateReport("report-42"))
    pending.onQueue("reports").delay(2.0)
    assert calls == []
    assert await pending == "job-1"
    assert await pending == "job-1"
    assert len(calls) == 1


asyncio.run(prove_dispatch())
```

Si construyes `PendingDispatch` directamente, el callback recibe los cuatro
argumentos posicionales del ejemplo. También debe aceptar las opciones de
tiempos y unicidad que configures por nombre. Solo se pasan las opciones
explícitas.

`dispatch()` rechaza inmediatamente lo que no sea una instancia de job. Los
métodos fluidos validan al llamarlos la sintaxis de los nombres y la demora.
La existencia de la conexión, la codificación del estado y la política efectiva
se comprueban al enviar. Maneja errores alrededor de la expresión completa.
Cancelar a otro consumidor que espera el mismo resultado no cancela el envío.
Cancelar al que inició la operación deja el pending cancelado; esperarlo de
nuevo no reenvía ni deshace una escritura ya realizada. Consulta la
[referencia de excepciones](api-reference.md#errores).

## Evitar jobs duplicados

La unicidad está desactivada por defecto. Para mantener un solo job activo
por informe, extiende el `GenerateReport` anterior en un módulo de jobs que
el worker pueda descubrir. La plantilla de `make:job` también incluye ambas
opciones y un método `uniqueId()` que devuelve `record_id`.

```python
from typing import ClassVar
from orionis.support.facades import Queue


class RefreshReport(GenerateReport):
    unique: ClassVar[bool] = True

    def uniqueId(self) -> str:
        return self.report_id


async def refresh() -> str:
    first = await Queue.dispatch(RefreshReport("sales")).onConnection("database")
    second = await Queue.dispatch(RefreshReport("sales")).onConnection("database")
    assert first == second
    return first
```

Ejecuta el ejemplo con el worker detenido para que el primer job siga en cola.
Un envío duplicado devuelve de inmediato el UUID del job activo. Conserva
los datos, la disponibilidad, los tiempos de reintento y el modo de liberación
originales. Una vez liberada la clave, el siguiente envío crea un job nuevo.

La clave combina **conexión, cola, clase del job e identificador con su tipo**.
Por defecto, `BaseJob.uniqueId()` devuelve `None` para admitir un solo job de
esa clase en la cola. Puedes sobrescribir este método síncrono para devolver
un entero, incluido el cero, o texto UTF-8 que no esté vacío ni contenga solo
espacios en blanco. `42` y `"42"` son claves distintas. Los booleanos son inválidos
como identificadores. Configura las opciones en la clase con `ClassVar` o una
asignación simple. Los campos de instancia existentes no activan la unicidad.

También puedes definir la política por envío con la clase `GenerateReport`
original. Este ejemplo presupone una conexión durable predeterminada.

```python
async def submit_reports() -> None:
    await Queue.dispatch(GenerateReport("sales"), unique_id="sales")
    await Queue.dispatch(GenerateReport("sales")).unique("sales")
    await Queue.dispatch(
        GenerateReport("daily"),
        unique_until_processing=True,
        unique_id=42,
    )
    await Queue.dispatch(GenerateReport("daily")).uniqueUntilProcessing(42)
    await Queue.dispatch(RefreshReport("sales"), unique=False)
```

| Modo | ¿Cuándo puede entrar otro job con la misma clave? |
| --- | --- |
| `unique=True` o `.unique()` | Al eliminar el mensaje por éxito, borrado explícito, fallo terminal o vaciado de la cola. La demora, las reservas, su vencimiento, `release()` y los reintentos automáticos conservan la clave. |
| `unique_until_processing=True` o `.uniqueUntilProcessing()` | En la primera reserva correcta, incluso antes de entrar en `handle()`. Los siguientes intentos del job original no vuelven a tomar la clave. |

Un `unique_id` explícito activa la unicidad y sustituye a `uniqueId()`. Los
argumentos omitidos o con valor `None` heredan la configuración de la clase.
Si ambas opciones están activas, la primera reserva libera la clave. Usa
`unique=True, unique_until_processing=False` para cubrir todo el ciclo aunque
la clase indique otra cosa. Prevalece el último modo fluido y conserva el ID
elegido salvo que lo cambies. Con `unique=False` o `.unique(enabled=False)`
desactivas la unicidad solo para ese envío. Es inválido combinar `unique=False`
con un ID explícito o con `unique_until_processing=True`.

Usa [database o Redis](drivers-and-configuration.md) para coordinar procesos.
[Actualiza primero los workers](workers-and-failures.md). Mantén las operaciones
de negocio idempotentes porque un worker puede reintentar el mismo job.

## Distintos tiempos de reintento en una misma cola

### Enviar dos veces la misma instancia

Con la unicidad desactivada, llama dos veces a `dispatch`. Cada mensaje recibe
su propio ID y su propia política. Tras un fallo que admite reintento, el primero
vuelve a estar disponible en 240 segundos y el segundo en 5 segundos.
Ambos usan `tries = 3` de `GenerateReport`.

```python
from orionis.support.facades import Queue


async def enqueue_twice() -> tuple[str, str]:
    job = GenerateReport("report-42")
    first = await (
        Queue.dispatch(job)
        .onConnection("database")
        .onQueue("reports")
        .timeout(180)
        .retryAfter(210)
        .backoff(240)
    )
    second = await (
        Queue.dispatch(job, timeout=10, retry_after=30, backoff=5)
        .onConnection("database")
        .onQueue("reports")
    )
    return first, second
```

Los argumentos por nombre y los métodos fluidos configuran las mismas
opciones. Si repites una opción, prevalece el último valor. Cada opción
toma primero el valor del envío, luego el de la clase y por último el de
la configuración. Si omites un argumento o pasas `None`, heredas su valor.
Ninguno de los envíos modifica la instancia ni su clase.

`timeout` y `retry_after` aceptan segundos positivos y finitos. Para
`backoff`, pasa una demora finita no negativa o una lista o tupla no vacía
de esas demoras. El envío copia la secuencia a una tupla. Cada valor se
valida de inmediato. Al hacer `await`, el gestor comprueba que el `timeout`
efectivo sea estrictamente menor que el `retry_after` efectivo.

### Definir valores predeterminados por clase

Usa `backoff` para definir la espera tras un fallo que admite reintento.
Ambos jobs heredan `tries = 3` y el método `handle` de `GenerateReport`
del ejemplo anterior. Comparten la cola `reports` de la conexión `database`.

```python
from orionis.support.facades import Queue


class AnnualReport(GenerateReport):
    timeout = 180.0
    retry_after = 210.0
    backoff = (240.0,)


class DailyReport(GenerateReport):
    timeout = 10.0
    retry_after = 30.0
    backoff = (5.0,)


async def enqueue_reports() -> None:
    for report in (AnnualReport("annual-42"), DailyReport("daily-42")):
        await Queue.dispatch(report).onConnection("database").onQueue("reports")
```

Tras un error o timeout que admite reintento, el informe anual vuelve a
estar disponible en 240 segundos y el diario en 5 segundos. Un único valor
en `backoff` se aplica a ambos reintentos. El worker libera la reserva al
programar el reintento, por lo que la espera puede superar `retry_after`.

`timeout` limita la ejecución de cada intento. `retry_after` determina
cuándo otro worker puede recuperar una reserva si el primero se detiene
sin confirmarla. Se usa la duración de reserva de la conexión cuando ni el
envío ni la clase definen `retry_after`.
[Actualiza todos los workers](workers-and-failures.md) antes de enviar
este nuevo campo.
