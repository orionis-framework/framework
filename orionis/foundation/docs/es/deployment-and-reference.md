# Despliegue y diagnóstico

Configura el arranque y el entorno de la aplicación antes de iniciar un worker. El [ciclo de vida](application-lifecycle.md) explica la preparación y el cierre. La [referencia de API](api-reference.md) reúne los métodos y contratos.

## Resolver el inicio del servidor

El comando `orionis serve` prepara un inicio de Granian para desarrollo. Su interfaz predeterminada es RSGI. Usa `--interface asgi` para ASGI. Las opciones explícitas `--host` y `--port` prevalecen sobre los ajustes de aplicación cuando existen. Si faltan esos valores, el puerto es 8000 y el host es `127.0.0.1` en desarrollo o `0.0.0.0` en producción. El comando usa el punto de importación registrado por la aplicación y monta el disco público si su directorio existe. [Comando serve](../../../console/commands/serve/serve.py) · [Opciones de inicio](../../../console/commands/serve/launch.py)

Usa `--export` para imprimir el comando resuelto sin abrir un socket. La recarga de desarrollo observa las rutas de invalidación del arranque existentes o la raíz de aplicación si faltan. El modo producción y `--no-reload` desactivan la recarga automática. [Referencia de comandos](../../../console/docs/es/built-in-commands.md)

```shell
uv run --locked orionis serve --interface asgi --host 127.0.0.1 --port 8000 --no-reload --export
uv run --locked orionis serve --interface rsgi --host 127.0.0.1 --port 8000 --no-reload --export
```

## Ejecutar la aplicación HTTP bajo un supervisor

Configura el entorno y el modo de depuración antes de arrancar los workers. Ajusta los hosts permitidos y la confianza en cabeceras reenviadas según los proxies reales. Mantén el mismo `APP_KEY` entre los workers que comparten datos cifrados. [Configuración de app](../../../../config/app.py) · [Ajustes de hosts y proxies](../../../http/docs/es/middleware-and-security.md) · [Configuración de la clave](../../../encrypter/docs/es/README.md)

```dotenv
APP_ENV=production
APP_DEBUG=false
```

Con el arranque predeterminado de una aplicación, Granian importa `bootstrap.app:app` desde la raíz del proyecto. Este ejemplo usa ASGI y escucha en loopback para un proxy local o una prueba básica. Usa `--interface rsgi` para el adaptador RSGI de Granian. Si la aplicación cambió el punto de importación o sirve el disco público mediante Granian, usa los valores que muestra `serve --export` en el supervisor. [CLI y opciones de despliegue de Granian](https://github.com/emmett-framework/granian#readme) · Ruta de ejemplo (`bootstrap/app.py`)

```shell
uv run --locked python -B -m granian --interface asgi --host 127.0.0.1 --port 8000 --no-reload bootstrap.app:app
```

El servidor HTTP controla el arranque y el cierre. Dale tiempo para dejar de aceptar trabajo y ejecutar los hooks de cierre antes de sustituir un worker. El arranque puede reutilizar la configuración compilada. Actualiza o invalida instantáneas desactualizadas cuando cambie la configuración y protege la caché como parte de la configuración de aplicación. [Ciclo de vida](application-lifecycle.md) · [Rutas y caché](paths-and-caching.md)

## Comprobar salud, mantenimiento y trabajo en segundo plano

La ruta integrada de salud es `/up` por defecto y se puede cambiar con `withRouting(health=...)`. Su respuesta es 200 fuera de mantenimiento y 503 en mantenimiento. Usa una sonda que corresponda a la ruta configurada y añade una comprobación específica si la disponibilidad depende de un servicio externo. `orionis down` y `orionis up` cambian el marcador de mantenimiento. Un marcador corrupto o ilegible se interpreta como mantenimiento. [Respuesta de salud](../../../http/default/responses.py) · [Comandos de mantenimiento](../../../console/docs/es/built-in-commands.md)

La [referencia HTTP](../../../http/docs/es/openapi.md) está desactivada por defecto. Si la activas con `docs="/docs"` u otra ruta en `withRouting()`, revisa el acceso antes de exponer el servidor. En desarrollo con depuración activa, muestra un inventario interno. En otras configuraciones solo muestra las operaciones expresamente públicas. Restringe el acceso al HTML y al JSON o usa `docs=None` en `withRouting()` para desactivar la ruta integrada. Tras activarla, moverla o desactivarla, renueva las cachés de arranque y de rutas y reinicia todos los procesos HTTP.

Ejecuta los comandos persistentes de colas y del planificador como procesos supervisados separados cuando la aplicación los use. `orionis queue:work` consume trabajos desde la conexión de cola seleccionada y `orionis schedule:work` ejecuta las tareas programadas. Configura sus almacenes antes de iniciarlos. Los servidores MCP sobre STDIO usan `orionis mcp:start NAME`. Los mensajes de protocolo se envían a stdout. [Workers de cola](../../../queues/docs/es/workers-and-failures.md) · [Tareas programadas](../../../console/docs/es/task-scheduling.md) · [Transportes MCP](../../../mcp/docs/es/transports-and-configuration.md)

## Diagnosticar problemas de ejecución

| Síntoma | Comprobación |
| --- | --- |
| La consola no puede importar la aplicación | Ejecuta el comando desde la raíz y verifica el módulo `bootstrap.app` y su exportación `app`. |
| El punto de importación o la dirección no coinciden con el despliegue | Revisa `serve --export` y el directorio de trabajo, la interfaz y las opciones del supervisor. |
| Los proveedores están preparados y HTTP aún no está disponible | Revisa el arranque del kernel por separado de `app.areProvidersBooted`. `app.isHttpReady` requiere ambas fases. |
| Falta un cambio de configuración o de rutas | Revisa las rutas de invalidación y el [estado de la caché compilada](paths-and-caching.md). |
| HTTP devuelve una respuesta de mantenimiento | Comprueba la configuración de aplicación y el marcador compartido de mantenimiento. |

Los bloqueos asíncronos coordinan la preparación simultánea de proveedores y kernels dentro del bucle de servicio. Los ámbitos de petición son locales al contexto. Mantén el estado mutable en su entorno de ejecución propietario cuando uses varios hilos o bucles. El monitoreo opcional de desconexión HTTP usa una cola ASGI limitada a ocho mensajes y uno retenido por el productor, o un monitor RSGI. Puede cancelar trabajo HTTP cuando se desconecta el cliente. El despacho WebSocket omite ese monitor del cuerpo. [Implementación de Application](../../application.py) · [Ciclo de la petición HTTP](../../../http/docs/es/request-lifecycle.md)

[Índice del módulo](README.md)
