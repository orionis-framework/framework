# Persistencia y recarga de dotenv

El servicio de entorno lee y escribe un archivo dotenv en UTF-8. Usa `Env.get()` o `env()` para consultar un valor del proceso y `Env.all()` para consultar los datos del archivo. Las firmas y los valores de retorno están en la [referencia de API](api-reference.md).

## Seleccionar el archivo

La primera construcción satisfactoria de `DotEnv` fija la ruta resuelta para todo el proceso. Por defecto usa `.env` en el directorio de trabajo de ese momento. Una llamada explícita a `DotEnv(path)` expande `~`, resuelve la ruta y crea un archivo vacío si falta. El directorio padre debe existir. Las llamadas posteriores reutilizan la instancia y su ruta original. Elige una ruta explícita antes de usar la fachada o iniciar la configuración de la aplicación. Si distintas pruebas necesitan distintos archivos, ejecútalas en procesos separados.

Cualquier primera llamada a la fachada puede inicializar el servicio, incluso `Env.get()` y las escrituras con `only_os=True`. El indicador limita la escritura o eliminación solicitada al proceso tras la inicialización. [Implementación de DotEnv](../../core/dot_env.py)

## Cargar valores y resolver referencias

La inicialización y `Env.reload()` procesan el archivo una sola vez con `python-dotenv`. En una interpolación como `${NAME}`, las entradas anteriores del archivo tienen prioridad sobre las variables que ya estaban en el proceso. Una referencia a una asignación posterior puede resolverse con el valor que existía en el proceso antes de publicar el archivo. Los mismos datos resueltos se usan para la instantánea del archivo y para el proceso. Las asignaciones del archivo sobrescriben las variables homónimas del proceso. Una clave sin `=` figura como `None` en la instantánea y deja intacta cualquier variable del proceso.

Define `PYTHON_DOTENV_DISABLED` en el proceso como `1`, `true`, `t`, `yes` o `y`, sin distinguir mayúsculas, para omitir la publicación en el proceso. La inicialización y la recarga siguen leyendo y procesando el archivo para `all()`. Las llamadas explícitas a `set()` y `unset()` siguen funcionando. Define el indicador antes de cargar el archivo que quieres inspeccionar sin publicar.

`Env.all()` crea un diccionario nuevo e interpreta los valores en caché en cada llamada, incluidos los mutables anidados. Las ediciones externas del archivo se reflejan ahí después de recargar. `Env.get()` lee `os.environ` e interpreta el valor actual. La guía de [configuración tipada](typed-configuration.md) explica los valores predeterminados y los prefijos de tipo. [Pruebas de persistencia](../../../../tests/environment/test_persistence_regressions.py)

## Persistir cambios o actualizar el proceso

| Operación | Archivo e instantánea | Proceso |
| --- | --- | --- |
| `Env.set(key, value)` | Escribe el valor serializado y actualiza la entrada de la instantánea. | Publica el mismo valor serializado. |
| `Env.unset(key)` | Elimina la entrada del archivo y de la instantánea. | Elimina la variable correspondiente. |
| `set()` o `unset()` con `only_os=True` | Conserva el archivo y la instantánea tras la inicialización. | Define o elimina la variable. |
| `Env.reload()` | Vuelve a leer el archivo seleccionado y sustituye la instantánea. | Publica las asignaciones resueltas si la carga está habilitada. Conserva las claves eliminadas del archivo. |

Usa `Env.unset()` para borrar una clave en ambos lugares. Una clave ausente se considera eliminada, aunque `python-dotenv` puede emitir un aviso. Quitar una asignación en un editor externo y recargar solo la retira de la instantánea. Pasa `only_os=True` para borrar la variable que queda en el proceso. Si el valor contiene una referencia dotenv, `set()` publica el texto serializado de inmediato y la recarga resuelve la referencia desde el archivo.

Las clases de configuración del framework consultan `Env` durante el arranque. Recargar este módulo actualiza el proceso y la instantánea del archivo. La configuración y los servicios ya inicializados siguen usando los valores que cargaron. Al desplegar una nueva configuración, reinicia los procesos afectados y aplica las reglas de invalidación de caché del proyecto. El arranque de este repositorio vigila `.env` junto con sus demás fuentes de configuración. Guarda las credenciales en un almacén de secretos del despliegue y restringe el acceso a los archivos que las contienen. [Caché de arranque](../../../foundation/docs/es/paths-and-caching.md) · [manual de cifrado](../../../encrypter/docs/es/README.md)

## Verificar el comportamiento en un proceso desechable

Ejecuta este ejemplo en un proceso de Python nuevo. Elige un archivo temporal antes de la primera llamada a la fachada, usa valores de prueba y restaura el entorno original del proceso al terminar.

```python
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orionis.environment import Env, env
from orionis.environment.core.dot_env import DotEnv


with (
    TemporaryDirectory() as directory,
    patch.dict(
        os.environ,
        {"ORIONIS_DOC_MODE": "process", "PYTHON_DOTENV_DISABLED": "0"},
    ),
):
    path = Path(directory) / ".env"
    path.write_text(
        "ORIONIS_DOC_MODE=file\nORIONIS_DOC_LABEL=${ORIONIS_DOC_MODE}\n",
        encoding="utf-8",
    )
    DotEnv(str(path))
    assert env("ORIONIS_DOC_MODE") == "file"
    assert Env.all()["ORIONIS_DOC_LABEL"] == "file"

    assert Env.set("ORIONIS_DOC_WORKERS", 4, "int")
    assert Env.set("ORIONIS_DOC_WORKERS", 8, "int", only_os=True)
    assert Env.get("ORIONIS_DOC_WORKERS") == 8
    assert Env.all()["ORIONIS_DOC_WORKERS"] == 4

    path.write_text("ORIONIS_DOC_WORKERS=int:4\n", encoding="utf-8")
    assert Env.reload()
    assert Env.get("ORIONIS_DOC_WORKERS") == 4
    assert Env.get("ORIONIS_DOC_MODE") == "file"
    assert "ORIONIS_DOC_MODE" not in Env.all()

    assert Env.unset("ORIONIS_DOC_WORKERS")
    assert Env.get("ORIONIS_DOC_WORKERS") is None
```

## Errores y concurrencia

- Las claves de las operaciones públicas de consulta y modificación siguen el patrón `[A-Z][A-Z0-9_]*`. La carga acepta nombres dotenv y comprueba antes de publicarlos que las claves del proceso tengan contenido y carezcan de `=` y NUL.
- `set()` rechaza caracteres NUL en el valor serializado antes de modificarlo. En Windows también comprueba que `KEY=VALUE` quepa en 32.767 unidades UTF-16, incluido el signo igual. Cuando la publicación está habilitada, la carga valida todas las asignaciones antes de actualizar el proceso.
- `Env.reload()` actualiza el singleton existente. Un archivo ilegible, un UTF-8 inválido o un valor que no se puede publicar provoca `RuntimeError` en la recarga y conserva la instantánea anterior. Si un `OSError` o `ValueError` sale de la inicialización o de la llamada delegada, la fachada devuelve `False`. Los errores de conversión de valores almacenados pueden aparecer después, en `get()` o `all()`.
- Un bloqueo de clase serializa el acceso al servicio dentro de un proceso. Las escrituras persistentes usan `python-dotenv` para reescribir el archivo mediante un temporal en el mismo directorio y sustituir el destino. Coordina por separado otros procesos o editores externos. El acceso al archivo es síncrono, así que evita escrituras persistentes frecuentes en el bucle de eventos.

[Índice del módulo](README.md) · [English](../en/operations-and-reference.md)
