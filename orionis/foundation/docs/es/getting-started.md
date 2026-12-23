# Crear e iniciar una aplicación

Usa `Application` para preparar la configuración, las rutas del sistema de archivos, los proveedores y los archivos de enrutamiento. El constructor establece el contenedor y la raíz del proyecto. `create()` carga la configuración de arranque y registra los servicios. Después, el servidor HTTP, el comando de consola o el worker sin servidor controla el inicio de su runtime.

## Probar el arranque en aislamiento

Ejecuta este ejemplo como programa independiente. Selecciona un archivo dotenv nuevo antes de cargar la configuración, usa una clave de cifrado efímera y restaura el entorno del proceso al terminar.

```python
import os
from base64 import b64encode
from pathlib import Path
from secrets import token_bytes
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orionis import Application
from orionis.environment.core.dot_env import DotEnv


key = "base64:" + b64encode(token_bytes(32)).decode("ascii")

with (
    TemporaryDirectory() as directory,
    patch.dict(os.environ, {"APP_KEY": key, "APP_CIPHER": "AES-256-GCM"}),
):
    root = Path(directory)
    DotEnv(str(root / ".env"))

    app = Application(base_path=root)
    app.withConfigApp(name="Docs", env="testing", debug=False, key=key)
    app.withConfigPaths(storage="var")
    app.withRouting(health="/ready")
    app.create()

    assert Application.current() is app
    assert app.isCreated and app.isBooted
    assert app.routeHealthCheck == "/ready"
    assert app.path("storage") == (root / "var").resolve()
    assert app.config("app.name") == "Docs"

    app.config("app.name", "Runtime Docs")
    assert app.config("app.name") == "Runtime Docs"
    app.resetRuntimeConfig()
    assert app.config("app.name") == "Docs"
```

Las llamadas encadenadas de configuración preparan el arranque. `config(key, value)` cambia la configuración activa después de crear la aplicación. Al restablecerla se recuperan los valores de arranque. Las clases de configuración del proyecto pueden reemplazar los valores de `withConfig…`. Consulta la [configuración](configuration.md) y las [rutas y cachés](paths-and-caching.md).

## Usar el arranque del proyecto

Desde la raíz del proyecto, lee `bootstrap/app.py` antes de cambiar sus registros. Construye `Application(base_path=...)` con la raíz del proyecto, registra las rutas, el middleware, los proveedores y los callbacks necesarios, y exporta la instancia como `app`. Llama a `create()` durante el arranque. Consulta el [ciclo de vida de la aplicación](application-lifecycle.md) para el registro de callbacks y el arranque.

| Registro de arranque | Uso en el punto de entrada |
| --- | --- |
| `withRouting(web=…, api=…)` | Archivos de rutas para endpoints HTTP. |
| `withRouting(inertia=…)` | Archivos exclusivos para [páginas y acciones de formularios de Inertia](../../../inertia/docs/es/README.md). |
| `withRouting(websocket=…)` | Archivos de rutas WebSocket y Hub. |
| `withRouting(console=…)` | Archivos de rutas de consola. |
| `withRouting(ai=…)` | Declaraciones MCP que carga su proveedor de arranque inmediato. |
| `withRouting(health=…)` | Ruta de comprobación de salud. El valor predeterminado es `/up`. |
| `withRouting(docs=…)` | Ruta de la [referencia HTTP](../../../http/docs/es/openapi.md). Desactivada por defecto (`docs=None`). Usa `docs="/docs"` o una ruta personalizada para activarla. |

Cada argumento de archivos acepta una ruta, una lista de rutas o `None`. Escribe las rutas relativas desde la raíz de la aplicación. Los archivos con contenido deben importar desde `orionis.support.facades`. Los archivos deben existir para el arranque ordinario. Un nuevo registro de rutas reemplaza la configuración guardada de todos los contextos. Mantén la selección de archivos relacionados en una sola llamada. Consulta el [enrutamiento HTTP](../../../http/docs/es/routing.md), la [consola](../../../console/docs/es/README.md) y los [transportes MCP](../../../mcp/docs/es/transports-and-configuration.md).

Usa `uv run orionis tests` desde la raíz de la aplicación para ejecutar las pruebas mediante su ciclo de vida de consola. Para seleccionar las pruebas que quieres ejecutar, consulta la [guía de pruebas](../../../test/docs/es/writing-and-running-tests.md).

Consulta la [instalación](installation.md) para preparar el entorno, el [ciclo de vida de la aplicación](application-lifecycle.md) para elegir el punto de entrada y el [despliegue](deployment-and-reference.md) para configurar el servidor.

[Referencia de API](api-reference.md) · [Índice del módulo](README.md) · [English](../en/getting-started.md)
