# Metadatos de ejecución y publicación

Usa `orionis.metadata` cuando una aplicación o herramienta necesite la identidad del framework que Python ha importado. Las constantes están disponibles antes del arranque de la aplicación y se comparten entre solicitudes. Consulta la [referencia de API](api-reference.md) para ver los nombres exportados.

## Leer la versión en ejecución y la de la distribución

Usa `VERSION` para mostrar la versión del código del framework que se está ejecutando. Consulta `importlib.metadata.version(NAME)` para leer la versión registrada en la distribución instalada. Python puede importar una copia del repositorio antes que una copia instalada en su ruta de importación. También puede importar directamente una copia del repositorio. Compara ambos valores y revisa `orionis.__file__` para identificar la copia importada.

```python
from importlib.metadata import PackageNotFoundError, version

import orionis
from orionis.metadata import NAME, VERSION

try:
    installed_version = version(NAME)
except PackageNotFoundError:
    installed_version = None

print(
    {
        "imported_from": orionis.__file__,
        "runtime_version": VERSION,
        "installed_version": installed_version,
    }
)
```

Las pruebas del repositorio exigen tres componentes numéricos para `VERSION`. Convierte los componentes a enteros para comparar versiones del framework con ese formato. Para otras versiones de distribución, usa la comparación compatible con PEP 440 que proporcione tu herramienta de empaquetado.

## Comprobar la versión mínima de Python

`PYTHON_REQUIRES` es una tupla `(mayor, menor)`. Compárala con el prefijo correspondiente de `sys.version_info`. La aplicación comprueba el mínimo cuando se inicializa su instancia única por primera vez. Las herramientas de instalación aplican `[project].requires-python` de los metadatos de distribución. Consulta la [validación de la aplicación](../../../foundation/application.py) y el [manifiesto del proyecto](../../../../pyproject.toml).

```python
import sys

from orionis.metadata import PYTHON_REQUIRES

minimum = ".".join(map(str, PYTHON_REQUIRES))
if sys.version_info[:2] < PYTHON_REQUIRES:
    raise RuntimeError(f"Orionis requires Python {minimum} or later")
```

## Usar los metadatos en salidas y diagnósticos

| Componente | Uso de los valores |
| --- | --- |
| [Comando `about`](../../../console/commands/support/about.py) | Muestra la versión, la descripción, el responsable del mantenimiento, el mínimo de Python y las URL de documentación y del repositorio. |
| [Lanzador del servidor](../../../console/commands/serve/launch.py) | Define `ORIONIS_FRAMEWORK_VERSION` y `ORIONIS_PYTHON_VERSION_REQUIRED` para los subprocesos del servidor. |
| [Funciones globales de plantillas](../../../view/globals/version.py) | Devuelve `VERSION` con `framework_version()` y la versión del intérprete en ejecución con `python_version()`. |
| [Páginas HTTP de excepción predeterminadas](../../../http/default/responses.py) | Añade la versión del framework al contexto de diagnóstico. |

Usa `DOCS`, `FRAMEWORK` y `SKELETON` para enlazar recursos del proyecto. Usa `API` si el consumidor necesita la URL JSON configurada de PyPI. El consumidor se encarga de las solicitudes y de sus errores.

```python
from urllib.parse import urlsplit

from orionis.metadata import API, DOCS, FRAMEWORK, NAME, SKELETON

links = {"documentation": DOCS, "framework": FRAMEWORK, "skeleton": SKELETON}
assert all(urlsplit(url).scheme == "https" for url in links.values())
assert API == f"https://pypi.org/pypi/{NAME}/json"
```

## Verificar la coherencia de una publicación desde el repositorio

Al preparar una publicación, compara los valores de ejecución con la tabla `[project]` del manifiesto. Las pruebas de metadatos comprueban los campos de identidad compartidos, el mínimo de Python y los enlaces a la documentación y al repositorio. Ejecuta este ejemplo desde la raíz del repositorio.

```python
from pathlib import Path
import tomllib

from orionis import metadata

with Path("pyproject.toml").open("rb") as source:
    project = tomllib.load(source)["project"]

assert project["name"] == metadata.NAME
assert project["version"] == metadata.VERSION
assert project["description"] == metadata.DESCRIPTION
assert project["requires-python"] == ">=" + ".".join(map(str, metadata.PYTHON_REQUIRES))
assert project["authors"][0]["name"] == metadata.AUTHOR
assert project["authors"][0]["email"] == metadata.AUTHOR_EMAIL
assert project["urls"]["Homepage"] == metadata.FRAMEWORK
assert project["urls"]["Repository"] == metadata.FRAMEWORK
assert project["urls"]["Documentation"] == metadata.DOCS
```

El paquete lee los metadatos de ejecución desde `framework.py`. En una compilación normal de la rueda de distribución, `setup.py` también copia el manifiesto al paquete `orionis`. Las pruebas de coherencia usan el manifiesto de la raíz del repositorio y omiten esas comprobaciones cuando el archivo falta. Consulta el [comando de compilación](../../../../setup.py) y las [pruebas de metadatos](../../../../tests/metadata/test_framework.py).

[Índice del módulo](README.md) · [English](../en/runtime-and-release.md)
