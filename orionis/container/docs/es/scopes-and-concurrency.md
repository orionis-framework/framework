# Ámbitos, aislamiento y concurrencia

## Ciclo de vida y aislamiento

Un ámbito (scope) agrupa las instancias de una unidad de trabajo. Llama a `beginScope()` para crear un `ScopeManager` nuevo y entra con `async with`. El bloque instala el gestor como ámbito actual en una `ContextVar`. Un ámbito anidado tiene sus propias entradas y restaura el ámbito exterior al salir. Cada gestor admite una sola entrada. El contenedor conserva el registro declarado con `scoped()` y cada ámbito crea y almacena su propia instancia cuando la necesita.

Una tarea hija de `asyncio` normalmente hereda el contexto vigente al crearla. El contexto heredado apunta al mismo gestor y comparte sus entradas con la tarea padre. Coloca un `asyncio.TaskGroup` dentro del ámbito para que las tareas dependientes terminen antes de que se cierre. Para ejecutar en paralelo unidades de trabajo que requieren estado separado, abre un ámbito nuevo dentro de cada tarea. Si una tarea hija sigue activa después de que el propietario salga del bloque, `getCurrentScope()` todavía puede devolver el gestor heredado con `isActive` en `False`. Intentar resolver un servicio `scoped` desde ese ámbito cerrado lanza `RuntimeError`.

`Container()` devuelve la misma instancia en cada llamada a una clase de contenedor determinada. Cada subclase tiene sus propios registros, alias y caché de singletons. Todas las clases de contenedor consultan el mismo ámbito activo para un contexto de ejecución. Como las entradas del ámbito se indexan por contrato, dos contenedores que resuelven el mismo contrato dentro del mismo ámbito pueden obtener la misma entrada. Abre ámbitos separados cuando los contenedores necesiten valores independientes para ese contrato.

## Resolver dentro de un ámbito

Registra el servicio durante la configuración inicial. En este ejemplo la tarea padre y la hija comparten una instancia del servicio. Cada ámbito, tanto el anidado como el que se abre después, crea la suya.

```python
import asyncio

from orionis.container.container import Container


class RequestState:
    pass


class ExampleContainer(Container):
    pass


async def main() -> None:
    container = ExampleContainer()
    container.scoped(None, RequestState)

    async with container.beginScope() as parent:
        first = await container.make(RequestState)
        async with asyncio.TaskGroup() as group:
            child = group.create_task(container.make(RequestState))
        assert child.result() is first

        async with container.beginScope() as nested:
            assert container.getCurrentScope() is nested
            assert await container.make(RequestState) is not first

        assert container.getCurrentScope() is parent
        assert await container.make(RequestState) is first

    assert container.getCurrentScope() is None
    async with container.beginScope():
        assert await container.make(RequestState) is not first


asyncio.run(main())
```

Llamar a `instance()` dentro de un ámbito activo guarda allí un objeto existente. Este objeto puede tener prioridad sobre un registro global o un singleton en caché del mismo contrato hasta salir del bloque. El registro de alias se hace a nivel global. Consulta [registros e invocación](bindings-and-invocation.md).

## Valores y limpieza del ámbito

- Usa `scope[key]` para leer directamente el valor almacenado y `scope.set(key, value)` para guardarlo. `await scope.get(key)` devuelve `None` si falta la clave, programa una corrutina almacenada como tarea compartida y espera una `asyncio.Task` existente. Si termina correctamente, guarda el resultado mientras la tarea siga ocupando la entrada original. `await scope.resolve(key)` lanza `KeyError` si el resultado es `None`. El contenedor lee directamente las entradas del ámbito al inyectar o resolver con `make()`. Usa `scope.get()` o `scope.resolve()` si necesitas esperar el resultado de la propia entrada.
- Si reemplazas un valor o `clear()` lo elimina mientras `get()` espera, el llamador recibe el resultado original y el ámbito conserva el cambio efectuado durante la espera. Si la tarea termina correctamente después de cerrar el ámbito, el llamador recibe `RuntimeError`. Cancelar un llamador que espera propaga una solicitud de cancelación a la tarea compartida. Una tarea fallida o cancelada permanece en su entrada hasta reemplazarla o eliminarla.
- Reemplazar una entrada, llamar a `clear()` o salir del ámbito cierra cualquier corrutina nativa descartada que siga sin iniciar. Reasignar el mismo objeto lo conserva. Quien aporta tareas externas, corrutinas en ejecución o recursos sigue siendo responsable de su ciclo de vida. La salida del ámbito descarta las referencias y restaura el contexto anterior. Cierra los servicios mediante sus propios gestores de contexto o en un bloque `finally`. Resuelve las dependencias de ámbito dentro de su unidad de trabajo y mantenlas fuera del estado de los singletons de larga duración.

## Concurrencia y errores

- La asignación del contenedor y la inicialización de sus registros base usan un bloqueo de hilo y una segunda comprobación dentro del bloqueo. Las llamadas repetidas al constructor conservan los registros existentes. Completa el registro global antes de iniciar el trabajo concurrente porque esa operación modifica diccionarios sin bloqueo. Los planes de reflexión e invocación se almacenan en caché.
- Si la resolución usa un único bucle de eventos, la primera construcción de un singleton, una instancia de ámbito o un proveedor diferido se serializa por la clave correspondiente. Los bloqueos de creación para servicios `scoped` pertenecen al ámbito, y ámbitos independientes pueden construir el mismo contrato en paralelo. Los bloqueos de singletons y proveedores pertenecen al contenedor y se reemplazan cuando la resolución pasa a otro bucle. Usa cada ámbito activo dentro de un solo bucle de eventos.
- Si falla o se cancela la construcción de un singleton o una instancia de ámbito, el bloqueo de creación se libera y otra llamada puede reintentarla. Si el proveedor diferido completó el registro y su arranque falla o se cancela, la siguiente resolución reintenta el arranque con el mismo registro. Consulta [proveedores y fachadas](providers-and-facades.md).
- La resolución recursiva de la misma clase concreta en un contenedor lanza `CircularDependencyException`. El contexto de resolución identifica el contenedor y la clase, de modo que contenedores independientes pueden construir la misma clase. Una tarea hija creada durante la resolución también hereda la cadena de dependencias vigente. La detección del ciclo se ejecuta antes de esperar un bloqueo de creación al que se vuelve a acceder por esa cadena.
- Resolver un servicio `scoped` sin ámbito, escribir en un ámbito cerrado y volver a entrar en el mismo gestor lanzan `RuntimeError`. Consulta la [referencia de API](api-reference.md) para ver los errores de registro y resolución.

## Integración con el framework

El framework abre ámbitos para solicitudes HTTP admitidas, conexiones WebSocket gestionadas por el kernel HTTP, ejecución de comandos CLI, intentos de ejecución de trabajos en cola, invocaciones de métodos de realtime y despacho de solicitudes MCP por stdio. Para un punto de entrada asíncrono que llamas directamente, usa `async with app.beginScope()` si requiere servicios `scoped`.

Fuentes [kernel HTTP](../../../http/kernel.py), [reactor de consola](../../../console/core/reactor.py), [worker de colas](../../../queues/worker.py), [runtime de realtime](../../../realtime/runtime.py), [transporte MCP por stdio](../../../mcp/transport/stdio.py).

[Índice del módulo](README.md) · [Container](../../container.py) · [ScopeManager](../../context/manager.py) · [ScopedContext](../../context/scope.py)
