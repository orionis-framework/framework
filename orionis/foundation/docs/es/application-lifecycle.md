# Ciclo de vida y propiedad de recursos

Foundation distingue la configuración de arranque, el inicio de los proveedores y los puntos de entrada de cada runtime. Usa la señal de disponibilidad correspondiente a quien consume la aplicación. Existe una sola instancia de `Application` por subclase concreta. Construir la misma clase otra vez reutiliza su primera raíz. Usa un proceso nuevo para una aplicación independiente con sus propias fachadas.

## Elegir la etapa que necesita el código

| Etapa | Comportamiento y disponibilidad |
| --- | --- |
| `Application(base_path=...)` | Resuelve la raíz e inicializa el contenedor. `Application.current()` puede devolver la instancia antes de que la configuración esté disponible. |
| `app.create()` | Carga o restaura la configuración de arranque, registra servicios y deja pendientes los hooks asíncronos de los proveedores de arranque inmediato. `isCreated` e `isBooted` indican esta etapa. |
| `await app.boot()` | Asegura la creación y espera el arranque de los proveedores de inicio inmediato. Adquiere el ciclo de vida sin servidor para HTTP saliente y el reporte de fallos. `areProvidersBooted` refleja el estado de los proveedores de inicio inmediato. |
| Inicio HTTP | Completa el arranque de los proveedores, ejecuta los callbacks globales y de HTTP e inicia el kernel. `isHttpReady` exige que los proveedores y ambos manejadores HTTP estén listos. |
| `await app.handleCommand(args)` | Inicializa el kernel de consola, completa el arranque de los proveedores, ejecuta los callbacks globales y de CLI, ejecuta el comando y devuelve su código de salida. |

`create()` registra la instancia como `IApplication` y publica los metadatos de los proveedores diferidos antes del registro de los proveedores de arranque inmediato. La validación de la configuración, la zona horaria y el idioma se aplican antes de ese registro, incluso cuando se restaura la caché de arranque. Consulta la [configuración](configuration.md) para los cambios en ejecución, el manejo de la zona horaria y la restauración de los valores de arranque.

Los proveedores de arranque inmediato se registran de forma síncrona. Un método de inicio síncrono se ejecuta durante la creación. Los métodos asíncronos se ejecutan en orden bajo un bloqueo compartido. Si uno falla o se cancela, el proveedor pendiente queda al frente para el reintento. Los proveedores diferidos se registran e inician cuando se resuelve un servicio declarado. Consulta [proveedores y fachadas](../../../container/docs/es/providers-and-facades.md).

## Puntos de entrada web, consola y MCP

ASGI invoca la aplicación exportada con ámbitos `http`, `websocket` o `lifespan`. Los servidores RSGI usan `__rsgi__` para atender peticiones y `__rsgi_init__` y `__rsgi_del__` para el arranque y el cierre en su bucle de eventos. La disponibilidad HTTP describe la preparación dentro del proceso. Verifica los sockets en escucha y las dependencias externas mediante las comprobaciones de tu despliegue.

Durante el arranque normal del servidor, Foundation ejecuta los callbacks de inicio antes de publicar ambos manejadores HTTP. Una primera petición sin arranque de lifespan puede inicializar el kernel HTTP bajo demanda y completar los proveedores. En ese caso quedan sin ejecutar los callbacks de inicio de la aplicación. Usa un servidor con soporte de ciclo de vida cuando esos callbacks inicialicen recursos. Si no se puede programar un manejador HTTP monitorizado o su monitor de desconexión, Foundation cierra la corrutina rechazada y espera la finalización de la tarea bajo su control antes de propagar el error. [Ciclo de vida de una petición HTTP](../../../http/docs/es/request-lifecycle.md)

El punto de entrada de consola inicia su kernel antes del ciclo de vida del comando. Una vez que comienza la ejecución del comando, Foundation intenta el cierre incluso si la ejecución falla o se cancela. Las pruebas lanzadas por consola usan este ciclo. El proveedor MCP carga las declaraciones `ai` durante el arranque de los proveedores de inicio inmediato, también cuando un llamador arranca la aplicación sin servidor. Los comandos MCP locales por STDIO, como `mcp:start`, recorren el ciclo de CLI y reservan stdout para el protocolo. [Transportes MCP](../../../mcp/docs/es/transports-and-configuration.md) · [Guía de pruebas](../../../test/docs/es/writing-and-running-tests.md)

## Registrar callbacks y cerrar recursos propios

Registra callbacks de `Lifespan.STARTUP` o `Lifespan.SHUTDOWN` con `app.on(..., runtime=...)`. Usa `Runtime.HTTP` o `Runtime.CLI` para elegir un runtime. Solo `None` se aplica a ambos. Se aceptan las cadenas correspondientes `"http"` y `"cli"`. Una cadena desconocida lanza `ValueError` y un selector de otro tipo lanza `TypeError`.

Los callbacks pueden ser síncronos o asíncronos. El contenedor resuelve sus argumentos. Los callbacks globales y del runtime forman un conjunto por evento. Agrupa los pasos dependientes en un solo callback cuando el orden sea importante. El cierre intenta los callbacks restantes después de una excepción ordinaria en otro callback y conserva el primero de esos fallos.

Usa `await app.boot()` y `await app.aclose()` para trabajar sin servidor ni comando. El arranque y el cierre sin servidor dejan los callbacks HTTP y CLI bajo el control de sus respectivos runtimes. El cierre libera el ciclo de vida de HTTP saliente para el proceso sin servidor. El último responsable del reporte de fallos espera las tareas supervisadas y cierra el registrador compartido. Si otro runtime sigue usando los recursos compartidos, los conserva. Cierra los recursos propios del worker en su rutina de limpieza. El estado de creación y los servicios registrados persisten después del cierre sin servidor. [Ciclo de vida del reporte de fallos](../../../failure/docs/es/handling-exceptions.md)

Este ejemplo independiente confirma que la creación deja pendiente el proveedor asíncrono y que el arranque y el cierre sin servidor dejan los callbacks HTTP bajo el control del servidor.

```python
import asyncio
import os
from base64 import b64encode
from pathlib import Path
from secrets import token_bytes
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orionis import Application
from orionis.container.providers import ServiceProvider
from orionis.environment.core.dot_env import DotEnv
from orionis.foundation.enums import Lifespan, Runtime


class Catalog:
    ready: bool = False


class CatalogProvider(ServiceProvider):
    def register(self) -> None:
        self.app.singleton(None, Catalog)

    async def boot(self) -> None:
        catalog = await self.app.make(Catalog)
        catalog.ready = True


async def expect_http_runtime() -> None:
    raise AssertionError("This hook belongs to an HTTP server")


async def main() -> None:
    key = "base64:" + b64encode(token_bytes(32)).decode("ascii")
    with (
        TemporaryDirectory() as directory,
        patch.dict(os.environ, {"APP_KEY": key, "APP_CIPHER": "AES-256-GCM"}),
    ):
        root = Path(directory)
        DotEnv(str(root / ".env"))
        app = Application(base_path=root)
        app.withConfigApp(key=key, env="testing", debug=False)
        app.withProviders(CatalogProvider)
        app.on(Lifespan.STARTUP, expect_http_runtime, runtime=Runtime.HTTP)
        app.on(Lifespan.SHUTDOWN, expect_http_runtime, runtime=Runtime.HTTP)

        app.create()
        assert app.isCreated and app.isBooted
        assert not app.areProvidersBooted

        try:
            await app.boot()
            assert app.areProvidersBooted
            assert not app.isHttpReady
            assert (await app.make(Catalog)).ready
        finally:
            await app.aclose()


asyncio.run(main())
```

## Modo de mantenimiento efectivo

Después de la creación, `app.underMaintenance()` consulta `app.path("storage_framework") / "maintenance"`. El marcador `down` activa el mantenimiento y `up` lo desactiva. Si el archivo falta o contiene otro valor, el método comprueba si `app.maintenance` es `True`. Los fallos de lectura o decodificación activan el mantenimiento. Cada worker guarda el resultado durante un máximo de 100 ms. Consulta el [despliegue](deployment-and-reference.md) para las opciones de operación.

[Implementación de Application](../../application.py) · [Pruebas de disponibilidad](../../../../tests/foundation/test_application_readiness.py) · [Referencia de API](api-reference.md) · [Índice del módulo](README.md) · [English](../en/application-lifecycle.md)
