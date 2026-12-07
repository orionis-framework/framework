# Rutas de aplicación y arranque compilado

Usa el registro de rutas de la aplicación para resolver los directorios del proyecto. Activa la compilación del arranque cuando quieras que otros procesos reutilicen los metadatos de inicio validados. Consulta las firmas en la [referencia de API](api-reference.md).

## Resolver directorios de aplicación

`Application(base_path=...)` establece la raíz absoluta de la aplicación, disponible en `app.basePath`. Si se omite, se usa el directorio de trabajo registrado al importar el módulo de aplicación de Foundation. Pasa la raíz del proyecto explícitamente en el archivo de bootstrap.

| Valor pasado a `withConfigPaths(...)` | Resolución |
| --- | --- |
| Cadena relativa | Relativa a `app.basePath`. |
| Cadena absoluta | La ruta absoluta indicada. |
| `Path` | Se resuelve con `Path.resolve()`. Un objeto relativo usa el directorio de trabajo actual. |
| `None` o clave conocida omitida | Ruta predeterminada del registro. |

Antes de crear la aplicación, llama a `withConfigPaths()` con todas las personalizaciones que quieras conservar. Cada llamada completada recalcula el mapa con los valores predeterminados y los valores suministrados. Los valores de claves conocidas deben ser cadenas, objetos `Path` o `None`. Los valores inválidos lanzan `TypeError` y conservan el mapa anterior. Las claves desconocidas se ignoran. `root` sigue ligado a `basePath`. El [registro de rutas integradas](../../core_paths.py) enumera los valores predeterminados.

Después de `create()` o de restaurar una instantánea compilada válida, `app.path("config")` devuelve un `Path` resuelto, `app.path("unknown")` devuelve `None` y `app.path()` devuelve un mapa de solo lectura. `Directory(app)` copia ese mapa y expone métodos con nombre, como `storageLogs()`. Usa `app.routingPaths()` para consultar los archivos de rutas configurados. Sus resultados son copias mutables. [Código de Directory](../../directory.py) · [Ciclo de vida de la aplicación](application-lifecycle.md)

## Activar y comprobar el arranque compilado

`app.compile(path=None, invalidation_paths=None)` es síncrono y devuelve `None`. Ejecútalo antes de los métodos de configuración del arranque y de `create()`. Prepara el directorio y restaura una instantánea válida si existe. El directorio predeterminado es `<basePath>/storage/framework/cache`. El bootstrap de este checkout elige explícitamente `storage/framework/bootstrap` y registra sus propias fuentes. [Bootstrap del checkout](../../../../bootstrap/app.py)

- `app.compiled` indica que la compilación está habilitada, incluso cuando falta la caché. `app.compiledPath` identifica el directorio. Las dos propiedades `compiledInvalidationPaths...` devuelven listas de las fuentes registradas explícitamente.
- Cuando falta una instantánea válida, `create()` ensambla los datos de arranque y guarda el artefacto `config`. Si hay una instantánea válida, `compile()` confirma la configuración restaurada y los métodos de configuración del arranque conservan esos valores. Los callbacks de ciclo de vida declarados con `app.on(...)` se registran de nuevo en cada proceso.
- Los cargadores de comandos y rutas usan sus propios artefactos `commands` y `routes` cuando corresponde. Las instancias de providers, los hooks registrados en el proceso y los cambios con `config()` siguen siendo locales. La optimización de bytecode Python es un comando separado.

Ejecuta este ejemplo en un proceso nuevo desde la raíz de un proyecto desechable, con Orionis disponible para importar, un directorio `config` y un archivo `.env` existentes y una clave de aplicación de prueba. Una segunda ejecución en un proceso nuevo reutiliza la caché mientras las fuentes supervisadas se mantengan iguales.

```python
from pathlib import Path

from orionis import Application
from orionis.foundation.directory import Directory


project = Path.cwd()
app = Application(base_path=project)
app.compile(
    path="storage/framework/bootstrap",
    invalidation_paths=["config", ".env"],
)
app.withConfigPaths(storage_logs="var/logs")
app.create()

assert app.compiled
assert app.compiledPath == project / "storage/framework/bootstrap"
assert app.path("storage_logs") == project / "var/logs"
assert Directory(app).storageLogs() == app.path("storage_logs")
```

## Invalidar o eliminar los archivos compilados

- Las rutas de entrada se resuelven respecto de `basePath` y solo se registran si ya existen como archivos o directorios. De cada directorio supervisado se recogen los archivos `*.py` de forma recursiva. Enumera explícitamente los archivos de otros tipos, como `.env`. Si una fuente falta cuando se llama a `compile()`, se omite.
- La caché de arranque supervisa siempre `core_paths.py`, `core_config.py` y `core_providers.py`. Comprueba el formato y la huella guardada de las fuentes, que usa la ruta resuelta, la fecha de modificación y el tamaño de cada archivo supervisado. También comprueba que la instantánea contenga las secciones y los descriptores de providers integrados. [Caché basada en archivos](../../../cache/file_based_cache.py)
- Un cambio solo en el entorno del proceso carece de huella de archivo. Elimina el artefacto antiguo cuando despliegues valores procedentes de variables cuyas fuentes queden fuera de las rutas supervisadas. Un artefacto corrupto también puede fallar al decodificarse. Inicia un proceso nuevo después de invalidar la instantánea.
- `orionis optimize:clear` elimina los archivos compilados `config`, `commands` y `routes` y limpia también bytecode Python y artefactos de compilación del paquete. Para retirar solo los datos compilados, usa el `app.compiledPath` efectivo del bootstrap de tu aplicación. [Comandos de Reactor](../../../console/docs/es/built-in-commands.md)
- `orionis bootstrap:config [file]` recupera la configuración que falta desde el esqueleto oficial y las plantillas de la versión instalada. El nombre opcional se indica sin `.py`. Un comando de bootstrap completado invalida los artefactos compilados existentes si crea o actualiza recursos. Durante la recuperación, Foundation omite la lectura y escritura de la instantánea compilada. [Comando de configuración](../../../console/commands/bootstrap/config.py)

La instantánea `config` contiene valores serializados que pueden incluir claves de cifrado y otras credenciales. Mantenla privada y fuera del control de versiones y genérala por separado para cada entorno. Consulta la [configuración en ejecución](configuration.md) para conocer la precedencia y el alcance de los cambios.

[Índice del módulo](README.md) · [English](../en/paths-and-caching.md)
