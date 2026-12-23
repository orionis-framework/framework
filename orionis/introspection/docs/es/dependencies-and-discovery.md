# Dependencias y descubrimiento de módulos

Usa `ReflectDependencies` para describir los argumentos de un invocable, `ModuleInspector` para descubrir o cargar componentes de la aplicación y `Reflection.module()` para inspeccionar el espacio de nombres de un módulo. Estas herramientas son síncronas y pueden usarse antes del arranque de Orionis.

## Firmas de dependencias

Pasa una clase o instancia a `ReflectDependencies(target)` para usar `constructorSignature()` o `methodSignature(name)`. Usa `callableSignature()` para un invocable y `Reflection.callable(fn).getSignature()` cuando necesites la firma de Python `inspect.Signature`. La firma de dependencias omite `*args`, `**kwargs` y el receptor que Python aporta al enlazar un método. Los parámetros `self` o `cls` de una función libre siguen siendo argumentos ordinarios. Un método sin enlazar que se inspecciona como invocable conserva su receptor.

Un `Signature` agrupa objetos `Argument` por nombre en `ordered`, `resolved` y `unresolved`. Cada argumento contiene el tipo, los nombres del módulo y la clase, la ruta del tipo, el valor predeterminado y los indicadores de parámetro de palabra clave y esquema. Los parámetros explícitos se clasifican en el orden en que se declararon.

| Parámetro | Metadatos de dependencia |
| --- | --- |
| Declara un valor predeterminado, incluido `None` | Resuelto. `type` se toma del valor predeterminado y `default` conserva ese valor. |
| Obligatorio, con un tipo integrado o sin anotación | Sin resolver. Normalmente el llamador suministra el valor. |
| Obligatorio, con una clase de aplicación disponible | Metadatos resueltos. El contenedor puede seleccionar un binding o construir la clase según sus reglas de resolución. |
| Obligatorio, con una subclase de `msgspec.Struct` | Metadatos resueltos con `is_schema=True`. Inyectar el esquema requiere un payload en el ámbito correspondiente de la aplicación. |
| Obligatorio, con una referencia adelantada no disponible | Conserva el nombre bajo `module_name="typing"` con `type is str`. La entrada tiene `resolved=True`, pero la resolución automática necesita un tipo disponible. |

```python
from msgspec import Struct

from orionis.introspection import ReflectDependencies


class Repository:
    pass


class Payload(Struct):
    title: str


def handler(
    repository: Repository,
    raw: str,
    /,
    tag,
    *extras,
    payload: Payload,
    limit=25,
    **options,
):
    return repository, raw, tag, payload, limit


signature = ReflectDependencies(handler).callableSignature()
assert list(signature.getAllOrdered()) == [
    "repository",
    "raw",
    "tag",
    "payload",
    "limit",
]
assert list(signature.getResolved()) == ["repository", "payload", "limit"]
assert list(signature.getUnresolved()) == ["raw", "tag"]
assert list(signature.getPositionalOnly()) == ["repository", "raw", "tag"]
assert signature.getKeywordOnly()["payload"].is_schema
assert signature.getKeywordOnly()["limit"].default == 25
```

`getKeywordOnly()` selecciona los parámetros exclusivos de palabra clave. `getPositionalOnly()` devuelve todos los argumentos fijos que se pueden pasar por posición, incluidos los que también admiten palabra clave. Usa `inspect.Signature.parameters` e `inspect.Parameter.POSITIONAL_ONLY` para identificar un parámetro marcado con `/`. `noArgumentsRequired()` comprueba si la firma recopilada está vacía. Una firma compuesta solo por parámetros con valores predeterminados admite una llamada sin argumentos y aun así devuelve `False`.

`Argument` y `Signature` son dataclasses inmutables. Los diccionarios de la firma siguen siendo mutables y se pueden compartir en la caché. Trátalos como datos de solo lectura. Usa `toDict()`, `resolvedToDict()` o `unresolvedToDict()` para obtener una copia superficial antes de editar un diccionario. `arguments()` devuelve una vista de los pares en orden.

### Anotaciones en tiempo de ejecución y caché

Las anotaciones de texto se evalúan en el módulo que define el invocable cuando es posible. En Python 3.14, una anotación diferida nativa cuyo nombre no está disponible puede conservarse como `ForwardRef` en la firma de inspección. Los metadatos de dependencias guardan ese nombre y usan `str` como marcador. Mantén los tipos inyectables disponibles en tiempo de ejecución o suministra los valores explícitamente. Inspecciona anotaciones de código de confianza, ya que su evaluación puede ejecutar expresiones de Python. Consulta la [guía del contenedor](../../../container/docs/es/README.md) para la invocación y la inyección.

```python
from annotationlib import ForwardRef

from orionis.introspection import ReflectDependencies, Reflection


def handler(missing: ExternalService, retries: int):
    return missing, retries


dependency = ReflectDependencies(handler).callableSignature().ordered["missing"]
assert (dependency.module_name, dependency.class_name) == ("typing", "ExternalService")
assert dependency.type is str and dependency.resolved
annotation = (
    Reflection.callable(handler).getSignature().parameters["missing"].annotation
)
assert isinstance(annotation, ForwardRef)
```

Dos cachés LRU locales al proceso conservan hasta 1024 entradas cada una para las firmas de inspección y las de dependencias. Los métodos enlazados de Python usan la función subyacente y el modo de enlace como claves, por lo que la inspección puede reutilizar firmas sin retener cada receptor. También se pueden inspeccionar invocables no hashables. Usa firmas estables. Si cambias intencionalmente los valores predeterminados, las anotaciones o un `__signature__` explícito, llama a `clearCache()` en el [reflector](reflection.md) correspondiente antes de volver a inspeccionar o invocar el objetivo. Esa invalidación no se coordina con cambios ni llamadas concurrentes.

Un método ausente provoca `AttributeError`. `callableSignature()` lanza `TypeError` para un objeto no invocable. Si no se puede inspeccionar la firma, se lanza `ValueError`.

## Descubrir archivos y cargar un componente

| Operación | Resultado |
| --- | --- |
| `ModuleInspector.discoverModules(base_path, target_path)` | Conjunto de nombres de módulos separados por puntos, relativos a la base resuelta. Cada `__init__.py` de un subdirectorio aporta el nombre del paquete. |
| `ModuleInspector.fileImportsAny(file_path, target_modules, allow_empty=False)` | Resultado booleano de buscar nombres exactos de módulos en los nodos `import` y `from ... import ...` del AST. En las importaciones relativas se compara el nombre del módulo sin resolver los puntos iniciales. |
| `ModuleInspector.loadClass(module_path, class_name)` o `loadClass(metadata=...)` | Atributo de clase actual. Proporciona ambos nombres u omítelos y pasa un mapeo con las claves `module` y `class`. También se admite un mapeo de solo lectura creado con `MappingProxyType`. |
| `ModuleInspector.discoverFrozenDataclasses(modules)` | Conjunto de tuplas `(file_stem, dotted_module, attribute_name, class_type)` para las dataclasses inmutables declaradas y decoradas en esos módulos. |

El descubrimiento devuelve un conjunto vacío si no existe el directorio objetivo. Lanza `ValueError` si el objetivo queda fuera de la raíz resuelta y propaga un `OSError` del recorrido. Omite `__pycache__` y `site-packages` y salta los directorios `.env`, `.venv`, `env` y `venv` que contienen un archivo `pyvenv.cfg`. Trata los nombres como candidatos y ordénalos si el proceso requiere un orden determinista. La raíz de la aplicación debe estar en la ruta de importación al cargar un candidato.

El análisis del AST respeta las codificaciones de archivos fuente de Python. Un archivo ausente, un conjunto de objetivos vacío o un código inválido o que no se puede decodificar producen `False`. `allow_empty=True` admite un archivo vacío o compuesto solo por espacios en blanco si el conjunto de objetivos contiene algún nombre. Se detectan importaciones escritas en cualquier parte del archivo, incluidas ramas condicionales. Los errores de acceso o de lectura del archivo se pueden propagar.

El descubrimiento en el sistema de archivos y el análisis del AST dejan el código fuente sin ejecutar. La carga de clases, la reflexión de módulos y el descubrimiento de dataclasses pueden ejecutar la inicialización del módulo. Úsalos con código importable de confianza. `loadClass()` reutiliza la caché de módulos de Python y lee el atributo actual en cada llamada. Lanza `ImportError` si falla la importación, `AttributeError` si falta el nombre y `TypeError` si el atributo no es una clase. El descubrimiento de dataclasses encapsula los errores de importación e inspección en `RuntimeError`.

El siguiente ejemplo usa el árbol del paquete instalado y una clase de la biblioteca estándar.

```python
from pathlib import Path

import orionis.introspection
from orionis.introspection import ModuleInspector

package = Path(orionis.introspection.__file__).resolve().parent
root = package.parent.parent
modules = ModuleInspector.discoverModules(root, package)
assert {"orionis.introspection", "orionis.introspection.modules.inspector"} <= modules
source = package / "modules" / "inspector.py"
assert ModuleInspector.fileImportsAny(source, {"pathlib"})
assert not ModuleInspector.fileImportsAny(source, {"pathlib.Path"})
assert (
    ModuleInspector.loadClass(metadata={"module": "pathlib", "class": "Path"}) is Path
)
```

## Inspeccionar un módulo importado

`Reflection.module(name)` construye un `ReflectionModule` a partir de un nombre de módulo separado por puntos. El reflector agrupa el espacio de nombres actual según el tipo de miembro y el prefijo del nombre. Las clases y funciones Python pueden incluir nombres importados o reexportados. Las constantes son valores no invocables cuyo nombre satisface `str.isupper()`. Los selectores de funciones síncronas y asíncronas usan `inspect.iscoroutinefunction()`. `getImports()` devuelve los atributos cuyo valor es un módulo. Para analizar importaciones escritas en el código usa `fileImportsAny()`.

`getClass()` y `getConstant()` devuelven `None` cuando el nombre no existe. Un nombre inválido o una importación fallida producen `TypeError` al construir el reflector. `getSourceCode()` lee el archivo con las reglas de codificación de Python y lanza `ValueError` si no puede leerlo. `getFile()` puede propagar errores de inspección para objetos sin un archivo accesible.

Los diccionarios de miembros se almacenan en la caché de cada reflector. `setClass()` y `removeClass()` modifican el módulo real y vacían la caché del reflector, incluidas clases, funciones, constantes, importaciones, código fuente y valores guardados mediante el acceso por clave. Tras cambios externos, llama a `clearCache()` en cada reflector que quieras reutilizar. Limita las mutaciones a módulos que controle tu código.

```python
from orionis.introspection import ModuleInspector, Reflection
from orionis.introspection.dependencies.entities.argument import Argument

name = "orionis.introspection.dependencies.entities.argument"
module = Reflection.module(name)
assert module.getClass("Argument") is Argument
assert module.getImports()["builtins"].__name__ == "builtins"
assert (
    "argument",
    name,
    "Argument",
    Argument,
) in ModuleInspector.discoverFrozenDataclasses({name})
```

Foundation encuentra entidades de configuración inmutables. El cargador de consola, el descubrimiento de migraciones y el gestor de colas buscan módulos candidatos en sus rutas configuradas. Usa el descubrimiento de archivos durante el arranque o desde herramientas de desarrollo para evitar recorridos síncronos mientras se atienden peticiones.

Consulta la [referencia de API](api-reference.md) para las firmas. El código está en la [implementación de dependencias](../../dependencies/reflection.py), el [inspector de módulos](../../modules/inspector.py) y el [reflector de módulos](../../modules/reflection.py). Las pruebas cubren el [enlace de métodos](../../../../tests/introspection/test_binding_regressions.py), las [anotaciones diferidas](../../../../tests/introspection/test_deferred_annotations.py), las [cachés de firmas](../../../../tests/introspection/dependencies/test_signature_cache.py) y el [descubrimiento](../../../../tests/introspection/modules/test_inspector.py).

[Índice del módulo](README.md) · [English](../en/dependencies-and-discovery.md)
