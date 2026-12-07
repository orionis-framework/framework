# Inspeccionar clases, invocables e instancias

Importa `Reflection` de `orionis.introspection`. Sus métodos estáticos seleccionan un reflector de forma síncrona y funcionan antes de arrancar la aplicación. El mismo paquete exporta las clases concretas de los reflectores.

| Punto de entrada | Cuándo usarlo |
| --- | --- |
| `Reflection.callable(fn)` | Funciones Python, lambdas y métodos ligados. La variante que acepta invocables con código también requiere metadatos de nombre y módulo. |
| `Reflection.concrete(cls)` | Clases concretas de usuario admitidas. La validación excluye clases integradas, abstractas, construcciones genéricas y de tipado reconocidas, protocolos y clases con `abc.ABC` como base directa. |
| `Reflection.abstract(cls)` | Clases para las que `inspect.isabstract()` devuelve verdadero. |
| `Reflection.instance(value)` | Instancias existentes cuya clase pertenece a un módulo distinto de `builtins`, `abc` y `__main__`. |
| `Reflection.module(name)` | Importar e inspeccionar un módulo por nombre. Consulta [dependencias y descubrimiento](dependencies-and-discovery.md). |

Usa los predicados para clasificar un objeto. `isAbstract()` sigue a `inspect.isabstract()` e `isConcreteClass()` aplica la validación del reflector concreto. `isInstance()` puede devolver verdadero para una instancia definida en `__main__`, donde `Reflection.instance()` lanza `ValueError`. Los reflectores de clases e invocables lanzan `TypeError` cuando reciben un objeto de una categoría incompatible. Consulta los predicados y firmas en la [referencia de la API](api-reference.md).

## Inspeccionar un invocable

```python
from orionis.introspection import Reflection


def greet(name: str, punctuation: str = "!") -> str:
    """Build a greeting."""
    return f"Hello, {name}{punctuation}"


reflected = Reflection.callable(greet)
assert reflected.getCallable() is greet
assert reflected.getName() == "greet"
assert reflected.getDocstring() == "Build a greeting."
assert list(reflected.getSignature().parameters) == ["name", "punctuation"]

greet.__defaults__ = ("?",)
reflected.clearCache()
assert reflected.getSignature().parameters["punctuation"].default == "?"
```

`getSignature()` devuelve un `inspect.Signature` de Python. `getDependencies()` devuelve los metadatos de dependencias de Orionis. Los reflectores de clases ofrecen `getMethodSignature()` para inspeccionar la firma y `methodSignature()` y `constructorSignature()` para obtener metadatos de inyección. Cuando una anotación diferida nativa no se puede resolver, la inspección la conserva como `annotationlib.ForwardRef`. Consulta las [firmas de dependencias](dependencies-and-discovery.md).

## Clasificar miembros

Los reflectores de clases concretas y abstractas construyen sus listas a partir de las declaraciones propias de la clase. El reflector de instancias enumera las propiedades declaradas en la clase de la instancia y también considera métodos heredados accesibles e invocables almacenados directamente en ella. Sus listas de atributos reúnen los valores almacenados, incluidos los slots heredados con valor, y omiten los invocables.

Usa `getPublic*()`, `getProtected*()` y `getPrivate*()` para seleccionar la visibilidad. Los selectores de métodos distinguen métodos de instancia, de clase y estáticos. Los selectores `Async` usan `inspect.iscoroutinefunction()`. Usa `Reflection.isAsyncGenFunction()` para identificar funciones generadoras asíncronas. Los métodos especiales, como `__init__`, tienen su propia lista en `getDunderMethods()`, disponible también como `getMagicMethods()`. Los selectores de atributos equivalentes agrupan datos con nombres dunder.

Los miembros privados usan su nombre de origen, como `__task`. El reflector reconoce el prefijo exacto que genera Python y omite los guiones bajos iniciales del nombre de la clase. Si el nombre de la clase contiene solo guiones bajos, el miembro conserva su nombre privado original. Si renombras una clase, los miembros transformados conservan el prefijo original.

```python
from orionis.introspection import Reflection


class Worker:
    category = "demo"

    def run(self, value: int) -> int:
        return value + 1

    async def stop(self) -> None:
        return None

    @staticmethod
    def __format(value: int) -> str:
        return str(value)


reflected = Reflection.concrete(Worker)
assert reflected.getAttribute("category") == "demo"
assert reflected.getPublicSyncMethods() == ["run"]
assert reflected.getPublicAsyncMethods() == ["stop"]
assert reflected.getPrivateStaticMethods() == ["__format"]
assert list(reflected.getMethodSignature("run").parameters) == ["self", "value"]
```

## Inspeccionar una clase abstracta

`Reflection.abstract()` puede inspeccionar la firma de un miembro abstracto sin construir la clase. `setAttribute()` y los métodos de eliminación modifican la clase abstracta y actualizan el estado de sus métodos abstractos en Python. Si una modificación externa cambia qué métodos son abstractos, actualiza ese estado con `abc.update_abstractmethods()` y limpia la caché del reflector.

```python
from abc import ABC, abstractmethod

from orionis.introspection import Reflection


class Store(ABC):
    @abstractmethod
    def fetch(self, key: str) -> bytes:
        """Read a value by key."""


reflected = Reflection.abstract(Store)
assert reflected.getClass() is Store
assert reflected.hasMethod("fetch")
assert reflected.getMethodSignature("fetch").return_annotation is bytes
```

## Inspeccionar y modificar una instancia

Usa una instancia de una clase definida en un módulo importado. Los métodos de escritura de atributos y métodos actúan sobre el objeto. `setMethod()` almacena el invocable como atributo de instancia, por lo que Python conserva sus argumentos tal como se declararon. `removeMethod()` elimina la sobrescritura del diccionario de la instancia si existe. En caso contrario, intenta borrar el método de la clase de la instancia, lo que puede afectar a las demás instancias. Un método heredado puede aparecer en las listas aunque la subclase no permita eliminarlo.

```python
from types import SimpleNamespace

from orionis.introspection import Reflection


worker = SimpleNamespace(label="demo")
reflected = Reflection.instance(worker)
assert reflected.getPublicAttributes() == {"label": "demo"}
assert reflected.setMethod("double", lambda value: value * 2)
assert list(reflected.getMethodSignature("double").parameters) == ["value"]
assert worker.double(3) == 6
reflected.removeMethod("double")
assert not reflected.hasMethod("double")
```

Usa `getPropertySignature()` o `getPropertyDocstring()` para inspeccionar el método de lectura de una propiedad. `getProperty()` puede ejecutarlo. El reflector de instancias lee la propiedad sobre el objeto y el reflector concreto llama al método de lectura con la clase como receptor. Usa el reflector de instancias para leer una propiedad que dependa del estado de la instancia.

## Código fuente y ciclo de la caché

El acceso al código fuente y a la ruta del archivo depende de los metadatos del objeto en Python. La búsqueda de código fuente para clases concretas e instancias puede devolver `None`. Si el archivo no está disponible, las clases concretas y abstractas pueden lanzar `ValueError` y las instancias pueden devolver `None`. La búsqueda de código fuente para clases abstractas lanza `ValueError` si la definición no está disponible. En el reflector de invocables, la búsqueda de código fuente traduce `OSError` a `AttributeError` y la búsqueda del archivo puede propagar `TypeError`.

El reflector guarda los resultados en una caché local. Las modificaciones realizadas a través del reflector invalidan los resultados afectados. Llama a `clearCache()` después de cambiar externamente atributos, valores predeterminados, firmas o identidad. Para estos cuatro reflectores, la llamada también limpia las cachés compartidas de firmas de dependencias y los planes de invocación registrados. Limpia cada reflector existente cuyos resultados locales deban actualizarse. Trata las listas y los diccionarios devueltos como metadatos y coordina los cambios en objetos compartidos con quienes los usan.

Consulta las implementaciones de [invocables](../../callables/reflection.py), [clases concretas](../../concretes/reflection.py), [clases abstractas](../../abstract/reflection.py) e [instancias](../../instances/reflection.py), junto con las pruebas de [clasificación de miembros](../../../../tests/introspection/test_member_regressions.py), [anotaciones diferidas](../../../../tests/introspection/test_deferred_annotations.py) e [invalidación de caché](../../../../tests/introspection/test_cache_invalidation.py).

[Índice del módulo](README.md) · [English](../en/reflection.md)
