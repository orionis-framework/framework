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
`python reactor make:job reports/generate_report` genera un job en `app_jobs`.
Para cambiar la ruta usa `app.withConfigPaths(app_jobs=...)` antes de crear
la aplicación, no una opción `queue.jobs`. Durante el arranque se descubren
clases concretas definidas en módulos de ese directorio, no las que solo se
importan allí. Cada ejecución abre un ámbito, registra `JobContext` e invoca
`handle` mediante el contenedor. Mantén disponibles en runtime las anotaciones
inyectables. Guarda IDs, no clientes, peticiones ni modelos activos.

## Estado persistido y seguridad

El serializer recoge slots públicos y anotaciones que no sean `ClassVar` a lo largo de la jerarquía. `tries`, `timeout` y `backoff` son política de clase, no estado. Se admiten strings, bytes, enteros, floats finitos, booleanos, `None` y listas/tuplas/diccionarios anidados con claves string. Objetos arbitrarios, atributos privados o estado de instancia no declarado son rechazados.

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

`PendingDispatch` no tiene destructor que envíe al perder referencia: descartarlo sin `await` no hace nada. Se puede esperar varias veces y el resultado se comparte, enviando una sola vez; opciones solo se modifican antes del primer await. No reutilices el mismo objeto como un segundo mensaje y no modifiques el job mientras otro consumidor espera su envío.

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

`dispatch()` rechaza inmediatamente lo que no sea una instancia de job. Los
métodos fluidos validan al llamarlos la sintaxis de los nombres y la demora.
La existencia de la conexión, la codificación del estado y la política efectiva
se comprueban al enviar. Maneja errores alrededor de la expresión completa.
Cancelar a otro consumidor que espera el mismo resultado no cancela el envío.
Cancelar al que inició la operación deja el pending cancelado; esperarlo de
nuevo no reenvía ni deshace una escritura ya realizada. Consulta la
[referencia de excepciones](api-reference.md#errores).
