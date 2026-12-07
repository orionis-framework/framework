# Referencia de la API de metadatos

[Índice del módulo](README.md) · [English](../en/api-reference.md)

Importa las constantes desde `orionis.metadata` o consúltalas en `orionis.metadata.framework`. El paquete enlaza los mismos valores con los nombres de `__all__`. [Exportaciones del paquete](../../__init__.py) · [Definiciones](../../framework.py)

El árbol de código incluye el [icono del framework](../../icon.svg) junto a los módulos Python.

| Nombre | Tipo | Significado |
| --- | --- | --- |
| `API` | `str` | Endpoint JSON de PyPI para la distribución Orionis. |
| `AUTHOR` | `str` | Nombre completo del mantenedor. |
| `AUTHOR_EMAIL` | `str` | Correo de contacto del mantenedor. |
| `DESCRIPTION` | `str` | Descripción del framework en una línea. |
| `DOCS` | `str` | URL raíz de la documentación. |
| `FRAMEWORK` | `str` | URL del repositorio principal del framework. |
| `NAME` | `str` | Identificador de la distribución `orionis`. |
| `PYTHON_REQUIRES` | `tuple[int, int]` | Versión mínima de Python como par `(mayor, menor)`. |
| `SKELETON` | `str` | URL del repositorio del esqueleto de aplicación. |
| `VERSION` | `str` | Versión numérica de tres partes del código cargado. |

## Inspeccionar las exportaciones

```python
import orionis.metadata as metadata

assert len(metadata.__all__) == 10
for name in metadata.__all__:
    assert getattr(metadata, name) is getattr(metadata.framework, name)
```

Trata los nombres exportados como de solo lectura. Python permite reasignar atributos del módulo y los nombres importados previamente conservan el valor anterior. Para actualizar una versión, modifica el archivo donde se definen las constantes y verifica los metadatos del paquete. [Ejecución y versiones](runtime-and-release.md)

## Comprobar la estructura de las URL

Las cuatro constantes de URL contienen ubicaciones HTTPS absolutas. Analízalas localmente para inspeccionar su estructura. El framework guarda estos valores como literales.

```python
from urllib.parse import urlsplit

from orionis.metadata import API, DOCS, FRAMEWORK, NAME, SKELETON

locations = tuple(map(urlsplit, (API, DOCS, FRAMEWORK, SKELETON)))
assert all(url.scheme == "https" and url.hostname for url in locations)
assert locations[0].hostname == "pypi.org"
assert locations[0].path == f"/pypi/{NAME}/json"
```
