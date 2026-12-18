# Comandos incluidos

Desde la raíz de la aplicación, ejecuta `uv run orionis <firma>`. Con el
entorno virtual activo, puedes usar `orionis <firma>` directamente.
`list` muestra los comandos disponibles en
la aplicación cargada, incluidos los propios. Añade `--help` a una firma
para consultar sus argumentos. El catálogo incluido se define en el
[registro del núcleo](../../core/commands.py). Para los códigos de salida
y los requisitos de arranque, consulta la
[ejecución programática](output-and-programmatic-execution.md).

```shell
orionis list
orionis make:console-command --help
orionis serve --help
```

## Generar componentes de aplicación

Todos los generadores de la tabla reciben un nombre. Los destinos siguen las
rutas efectivas de la aplicación. La tabla indica las opciones adicionales
cuando existen.

| Comando | Componente y opciones adicionales |
| --- | --- |
| `make:console-command` | Comando de consola. Requiere `--signature` / `-s` y acepta `--description` / `-d`. |
| `make:console-listener` | Listener de tareas programadas. |
| `make:contract`, `make:service` | Contrato o servicio de aplicación. |
| `make:provider` | Proveedor de servicios. `--deferred` genera un proveedor diferible. |
| `make:facade` | Fachada e interfaz. Requiere `--accessor` / `-a` y acepta `--contract` para indicar la clase de servicio calificada que se usa al generar los métodos. |
| `make:model`, `make:factory` | Modelo ORM o factoría de modelos. Una factoría acepta `--model` / `-m` para elegir un modelo dentro de la ruta de modelos de la aplicación. |
| `make:database-migration`, `make:database-seeder`, `make:database-schema` | Migración con marca de tiempo, seeder con marca de tiempo o esquema de tabla reutilizable. |
| `make:http-controller` | Controlador de recursos por defecto. `--invoke` genera una acción invocable y `--api` selecciona anotaciones de respuesta JSON. |
| `make:http-middleware`, `make:http-schema`, `make:http-schema-rule` | Middleware HTTP, esquema de validación o regla de validación. |
| `make:job` | Genera un job con `record_id` de tipo `int`, `str` o `None`. Para evitar duplicados por registro, activa `unique` en la [clase generada](../../../queues/docs/es/jobs-and-dispatch.md). |
| `make:mail` | Genera una notificación por correo. |
| `make:realtime-socket`, `make:realtime-hub` | Handler WebSocket invocable o hub Realtime. |
| `make:mcp-server`, `make:mcp-tool`, `make:mcp-resource`, `make:mcp-prompt` | Declaraciones MCP. |
| `make:test` | Caso de prueba de la aplicación. |

```shell
orionis make:job SendWelcomeEmail --help
orionis make:factory ProductFactory --help
```

Los generadores validan los identificadores Python, incluidos los nombres
finales de clases y módulos después de añadir prefijos o sufijos. Crean los
directorios de destino que faltan y conservan los archivos existentes. Los
nombres inválidos, las firmas de consola duplicadas y los destinos existentes
producen un diagnóstico y el código de salida `1`. El código generado sirve
como punto de partida. Aplicar migraciones, registrar rutas e iniciar workers
son acciones separadas.
[Implementación de plantillas](../../templates/stub.py) · [Definir comandos](commands-and-arguments.md)

Por ejemplo, `make:realtime-socket chat` genera `ChatSocket` en
`app/realtime/sockets/chat_socket.py` y `make:realtime-hub chat` genera
`ChatHub` en `app/realtime/hubs/chat_hub.py` con las rutas predeterminadas.
El stub del socket acepta la conexión, devuelve los mensajes de texto y
gestiona desconexiones. El hub extiende `Hub` y expone
`echo(message: str) -> str` mediante `@remote`. Los generadores usan
`app_realtime_sockets` y `app_realtime_hubs`, admiten nombres anidados como
`rooms/chat_hub.py` y añaden el sufijo una sola vez. Registra las clases en
el archivo de rutas WebSocket, por ejemplo con
`Route.websocket("/ws/chat", ChatSocket)` o `Route.hub("/realtime/chat", ChatHub)`.
[Rutas WebSocket](../../../http/docs/es/websockets.md) · [Hubs y métodos](../../../realtime/docs/es/hubs-and-methods.md)

## Añadir recursos de arranque

| Comando | Efecto |
| --- | --- |
| `bootstrap:api`, `bootstrap:web`, `bootstrap:websocket` | Crean o reutilizan los archivos de rutas y las rutas de componentes del contexto HTTP o WebSocket y registran las rutas en el bootstrap. |
| `bootstrap:console` | Añade las rutas de consola y las rutas de componentes para comandos y listeners de aplicación. |
| `bootstrap:ai` | Añade las rutas de IA y las rutas de componentes MCP. |
| `bootstrap:lifespan` | Crea o reutiliza el módulo de callbacks de ciclo de vida y lo registra en la aplicación. |
| `bootstrap:config [file]` | Restaura configuración faltante. Pasa un módulo como `http_client` sin `.py` u omítelo para restaurar todos los archivos faltantes. |

Los comandos de rutas concilian las rutas existentes con el código de
bootstrap. Rechazan modificaciones ambiguas, incluso cuando un helper
posterior o un alias puede reemplazar el enrutamiento de la misma
aplicación. En ese caso, registra el contexto en el punto donde la aplicación
configura sus rutas. Los archivos que ya existen conservan su contenido.
[Arranque y ciclo de vida](../../../foundation/docs/es/application-lifecycle.md)

`bootstrap:config` necesita acceso a la rama `master` del skeleton oficial.
Valida el árbol y comprueba el tamaño y el hash de blob de Git antes de crear
los archivos oficiales. Los módulos de configuración de la versión instalada
completan el árbol oficial cuando faltan allí. Las instalaciones desde código
fuente usan las plantillas correspondientes del checkout del framework.
Un nombre desconocido muestra las opciones disponibles.
[Código de recuperación](../../commands/bootstrap/_config.py)

```shell
orionis bootstrap:config --help
```

## Consultar y modificar los datos de aplicación

Los comandos de esta tabla aceptan `--database` / `-d` para elegir una
conexión configurada. Al omitirlo usan la conexión predeterminada.

| Comando | Efecto y opciones adicionales |
| --- | --- |
| `migrate`, `migrate:status` | Aplican migraciones pendientes o consultan su estado. `migrate --seed` también ejecuta seeders en la conexión elegida. |
| `migrate:rollback`, `migrate:reset` | Revierten lotes o todas las migraciones aplicadas. `--step` / `-s` de rollback cuenta lotes y el valor predeterminado es uno. |
| `migrate:refresh`, `migrate:fresh` | Revierten y reaplican las migraciones. Refresh admite `--step` / `-s` para limitar la reversión inicial. Fresh reconstruye el historial de migraciones y elimina el de seeders. |
| `seed`, `db:seed` | Ejecutan los seeders pendientes. |
| `db:show`, `db:table` | Inspeccionan la base de datos o una tabla. Show acepta `--counts` para contar filas y `--views` para incluir vistas. Table requiere el nombre de tabla como argumento posicional. |
| `db:wipe` | Elimina objetos del esquema de usuario en la conexión seleccionada. Requiere confirmación en terminal o `--force` para continuar sin preguntar. |

Rollback, reset, refresh, fresh y wipe pueden eliminar datos. Selecciona la
conexión y revisa los métodos de reversión de las migraciones antes de
ejecutarlos. Contar filas en tablas grandes puede hacer costoso
`db:show --counts`.
[Migraciones y seeders](../../../database/docs/es/migrations-and-seeders.md)

```shell
orionis migrate:status --help
orionis db:show --help
orionis db:table --help
```

### Preparar el almacenamiento del framework

| Comando | Almacenamiento creado |
| --- | --- |
| `auth:migrate` | Tablas de autorización, PAT y contraseñas en la conexión predeterminada; los emisores JWT habilitados preparan además dos tablas refresh en su conexión configurada. Exige unicidad efectiva. |
| `cache:migrate` | Tablas de entradas y bloqueos del almacén de caché en base de datos configurado, incluso si el almacén predeterminado es otro. |
| `queue:migrate` | Prepara las tablas de mensajes y de unicidad (`<tabla>_unique`) de cada cola SQL y el repositorio de jobs fallidos. |
| `schedule:migrate` | Tabla de tareas del almacén del scheduler en base de datos configurado. |
| `session:migrate` | Tabla de sesiones configurada en la conexión de sesiones. |

Estos comandos crean las tablas que faltan y conservan las filas existentes.
Sus definiciones y conexiones pertenecen a cada servicio. Se ejecutan sin
iniciar workers ni usar las migraciones de aplicación en `database/`.
[Comandos de almacenamiento del framework](../../../database/docs/es/migrations-and-seeders.md#preparar-tablas-internas-del-framework)

## Servir, inspeccionar y probar

| Comando | Comportamiento |
| --- | --- |
| `serve` | Inicia Granian para desarrollo. Opciones `--interface` / `-i` (`asgi` o `rsgi`), `--host`, `--port` / `-p`, `--log`, `--no-reload` y `--export`. |
| `route:list` | Muestra las rutas HTTP y WebSocket registradas con sus nombres, acciones y middleware. Devuelve `1` cuando no encuentra rutas. |
| `openapi:export` | Genera un contrato local OpenAPI 3.2.1 de las rutas HTTP compiladas. Usa `--check` para compararlo con un archivo aprobado. |
| `test` (alias `tests`) | Ejecuta el motor de pruebas de Orionis. Un comando `tests` registrado por la aplicación tiene prioridad sobre el alias. Selecciona pruebas con `--start-dir` / `-s`, `--file-pattern` y `--method-pattern`. Controla la salida con `--verbosity` / `-v` (`0`, `1`, `2`), `--panel` o `--no-panel`. Usa `--fail-fast` / `-f` con `1` para detenerse al fallar o `0` para continuar. |

`serve` usa el host y el puerto de la configuración de aplicación salvo
que se indiquen explícitamente. La interfaz predeterminada es RSGI y
`--log` activa el registro de Granian con nivel info. La recarga de
desarrollo vigila las rutas de invalidación de bootstrap que
existen cuando están disponibles y usa la raíz de la aplicación en los
demás casos. El lanzador pasa por separado las rutas de proyecto, vigilancia
y disco público para admitir espacios. El modo de producción y
`--no-reload` desactivan la recarga. En Windows, `--no-reload` permite servir
dentro del proceso con un depurador conectado. `--export` imprime el comando
resuelto para PowerShell en Windows o un shell POSIX en los demás sistemas,
sin iniciar el servidor. [Ciclo de vida HTTP](../../../http/docs/es/README.md)

En Windows el lanzador normalmente inicia un worker separado. La aplicación
puede cargar extensiones nativas como NumPy durante el arranque o en la primera
petición que las usa. Al recargar o salir, el lanzador cierra su canal de control
para que el worker complete el apagado.

`test` devuelve `1` cuando el descubrimiento selecciona cero pruebas o algún
resultado falla o produce un error. Revisa la salida para confirmar la
selección efectiva. [Cómo escribir y ejecutar pruebas](../../../test/docs/es/writing-and-running-tests.md)

## Exportar el contrato HTTP

Usa una aplicación de confianza con configuración de construcción. El
arranque importa código de la aplicación. El exportador inspecciona las
rutas compiladas sin invocar sus acciones. La exportación funciona de forma
independiente de la referencia HTTP opcional, desactivada por defecto.
Para activarla, usa `docs="/docs"` o una ruta personalizada en la llamada
existente a `withRouting()`.

```shell
uv run orionis openapi:export --report
uv run orionis openapi:export --audience public --title Empresas --api-version 1.0.0 --output contracts/openapi.json
uv run orionis openapi:export --audience public --title Empresas --api-version 1.0.0 --output contracts/openapi.json --check
```

El primer comando escribe `openapi.json` y `report.json` en
`storage_app_private/openapi/internal/`. El informe contiene diagnósticos
privados. Déjalo fuera del directorio publicado incluso al elegir otro archivo
con `--output`. Las rutas relativas parten de la raíz de la aplicación.
`--server` admite una URL base HTTP(S) o un prefijo como `/v1`.

Las exportaciones públicas requieren `.document(visibility="public", ...)`
y una versión explícita de la API. Siempre activan `--strict`, que rechaza
selecciones vacías y contratos incompletos. `--check` compara los bytes sin
reemplazar el contrato. El código de salida es `0` al completar la operación,
`1` por errores de contrato o diferencias, `2` por opciones inválidas y `3`
por fallos de carga o de acceso a archivos.

Para generar un visor local usa `--ui-assets node_modules/swagger-ui-dist` con
los archivos verificados de `swagger-ui-dist@5.36.0` en un paso separado sin
`--check`. Con la ruta de ejemplo se crea `contracts/openapi-site/` junto al
JSON. El comando deja los archivos en el equipo. Consulta
[Generación y publicación de OpenAPI](../../../http/docs/es/openapi.md).

## Operar tareas programadas, colas y MCP

| Comando | Comportamiento |
| --- | --- |
| `schedule:list`, `schedule:work` | Listan los jobs programados o ejecutan el scheduler de la aplicación. |
| `queue:work [connection]` | Inicia un worker de cola. Incluye `--queue`, `--concurrency`, `--max-jobs` y `--stop-when-empty`. |
| `queue:failed`, `queue:retry id`, `queue:forget id` | Listan fallos, reenvían un job por su conexión original o eliminan su registro de fallo. |
| `queue:clear [connection]` | Elimina jobs pendientes de una cola lógica. `--queue` vale `default` por defecto. |
| `mcp:list`, `mcp:start name` | Listan los servidores declarados o inician por STDIO el servidor local registrado con el nombre indicado. |

Ejecuta `schedule:work` y `queue:work` con la supervisión apropiada para
procesos de larga duración. `queue:clear` descarta trabajo pendiente.
MCP STDIO reserva stdout para mensajes del protocolo. Un nombre local
desconocido se reporta en stderr con el código `1`.
[Programación](task-scheduling.md) · [Workers y fallos de cola](../../../queues/docs/es/workers-and-failures.md) · [Transportes MCP](../../../mcp/docs/es/transports-and-configuration.md)

## Inspeccionar y mantener la aplicación

| Comando | Comportamiento |
| --- | --- |
| `about`, `env` | Muestran los metadatos del framework o el entorno actual de la aplicación. |
| `optimize` | Valida los archivos Python compilándolos en memoria. Reporta fuentes inválidas y devuelve `1` ante errores de recorrido o validación. |
| `optimize:clear` | Elimina bytecode de la aplicación, artefactos de compilación de nivel superior y las cachés compiladas de configuración, comandos y rutas. Con la compilación activa, la aplicación reconstruye los metadatos compilados al cargarse. |
| `down`, `up` | Escriben el estado de mantenimiento en el almacenamiento del framework. Los workers HTTP observan el estado con sus consultas habituales. |
| `key:generate` | Genera la clave de cifrado de la aplicación. `--force` reemplaza la existente. Coordina el reemplazo con quienes leen datos previamente cifrados. |
| `clear:cache` | Vacía el almacén de caché configurado. `--store` selecciona un almacén incluido. El vaciado abarca el almacén. |
| `clear:views`, `clear:logs`, `clear:testing` | Eliminan las plantillas compiladas, los logs del framework o los resultados de pruebas en caché, respectivamente. |

[Compilación y rutas de caché](../../../foundation/docs/es/paths-and-caching.md) · [Cifrado](../../../encrypter/docs/es/README.md) · [Almacenes y bloqueos](../../../cache/docs/es/stores-and-locks.md)

## Consultar o instalar paquetes opcionales

`packages` lee un catálogo de extras y grupos de dependencias. `--list`
muestra el catálogo sin instalar. Para instalar de forma explícita, pasa
opciones como `s3`, `redshift` o `group:dev`. La instalación requiere `uv`
en `PATH` y apunta al intérprete de Python que ejecuta Orionis.
`--yes` / `-y` confirma la instalación, incluso en sesiones sin terminal
interactiva.

```shell
orionis packages --list
```

El catálogo toma el `orionis/pyproject.toml` empaquetado, el manifiesto
raíz del checkout del framework o, como último recurso, el manifiesto
de la aplicación. Las descripciones proceden de `[tool.orionis.packages]`
con claves como `extra:s3` y `group:dev`. Los requisitos conservan sus
marcadores de entorno y se deduplican. La instalación conserva el
manifiesto y el lockfile de la aplicación.
[Código del comando de paquetes](../../commands/support/install.py)

[Índice](README.md) · [Referencia de API](api-reference.md)
