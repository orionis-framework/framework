# Metadatos y compatibilidad de Orionis

Importa `orionis.metadata` para consultar la identidad del framework, la versión del código cargado, el mínimo de Python y las ubicaciones del proyecto. El paquete reexporta los valores definidos en `orionis.metadata.framework`. Puedes usarlos con la carga normal de módulos de Python, antes de iniciar la aplicación.

## Consultar la versión del framework cargado

```python
from orionis.metadata import NAME, PYTHON_REQUIRES, VERSION

minimum = ".".join(map(str, PYTHON_REQUIRES))
print(f"{NAME} {VERSION} requires Python {minimum} or newer.")
```

`VERSION` identifica el código del framework importado por el proceso. `PYTHON_REQUIRES` indica la versión mínima de Python como tupla `(mayor, menor)`. En este checkout vale `(3, 14)`.

| Objetivo | Guía |
| --- | --- |
| Consultar el tipo, la importación o el significado de una constante | [Referencia de API](api-reference.md) |
| Comprobar metadatos instalados o del repositorio y preparar una versión | [Ejecución y versiones](runtime-and-release.md) |

Consulta el [manual de Foundation](../../../foundation/docs/es/README.md) para la inicialización y el [manual de consola](../../../console/docs/es/README.md) para los comandos.

[Índice del módulo](../README.es.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
