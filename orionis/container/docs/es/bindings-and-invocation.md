# Registrar e invocar servicios

## Resolver un grafo de servicios

Usa `make` para resolver un contrato registrado o un alias. Si recibe una clase sin registrar, intenta construirla cuando ningún [proveedor diferido](providers-and-facades.md) la registra. Usa `build` cuando necesites una instancia nueva de la clase que pasas. Las dependencias de esa clase se resuelven con los registros activos.

```python
import asyncio
from abc import ABC, abstractmethod

from orionis.container.container import Container


class Greeter(ABC):
    @abstractmethod
    def greet(self, name: str) -> str:
        raise NotImplementedError


class EnglishGreeter(Greeter):
    def greet(self, name: str) -> str:
        return f"Hello, {name}!"


class WelcomeService:
    def __init__(self, greeter: Greeter) -> None:
        self.greeter = greeter


class GreetingContainer(Container):
    pass


async def main() -> None:
    container = GreetingContainer()
    container.singleton(Greeter, EnglishGreeter, alias="greeter")

    service = await container.make(WelcomeService)
    assert service.greeter is await container.make("greeter")
    assert service is not await container.build(WelcomeService)
    print(service.greeter.greet("Orionis"))  # Hello, Orionis!


asyncio.run(main())
```

`build(EnglishGreeter)` crea un `EnglishGreeter` nuevo aunque `make(Greeter)` haya guardado otro en caché. `build(Greeter)` requiere que `Greeter` sea instanciable y falla en este caso porque el contrato es abstracto. `build` puede activar un proveedor diferido o esperar a que termine antes de construir la clase solicitada.

## Elegir el ciclo de vida y registrar un servicio

| Registro | De dónde sale el objeto |
| --- | --- |
| `transient` | Crea un objeto nuevo en cada resolución. |
| `singleton` | Construye el objeto en la primera resolución y lo reutiliza en ese contenedor. |
| `scoped` | Construye el objeto en la primera resolución dentro del ámbito activo y lo reutiliza hasta que el ámbito termina. Requiere un ámbito activo. |
| `instance` | Devuelve el objeto aportado. Lo guarda en el ámbito activo si existe o en la caché de singletons cuando se registra fuera de un ámbito. |

`transient`, `singleton` y `scoped` crean registros globales incluso cuando se llaman dentro de un ámbito. Con `abstract=None`, la clase concreta actúa como contrato. Si indicas un contrato, el registro comprueba `issubclass(concrete, abstract)`. `instance` recibe un objeto inicializado, infiere `type(instance)` cuando `abstract=None` y comprueba `isinstance(instance, abstract)` cuando indicas el contrato. Los registros correctos devuelven `True`. Consulta la [referencia de la API](api-reference.md) para las firmas y la [guía de ámbitos](scopes-and-concurrency.md) para el ciclo de vida de los ámbitos y la concurrencia.

### Alias, reemplazos e instancias existentes

- Los alias son cadenas opcionales. El registro elimina los espacios en blanco de los extremos y rechaza un alias vacío. Las búsquedas usan el alias tal como quedó registrado. Solo los registros globales admiten alias, incluido `instance` cuando se llama fuera de un ámbito.
- Los contratos o alias globales duplicados y las entradas duplicadas en el ámbito activo provocan `ValueError` salvo con `override=True`. Una instancia puede tomar prioridad sobre el registro global en el ámbito activo sin `override=True` si allí todavía no hay una entrada para ese contrato. La instancia local se usa al resolver por contrato, por cualquier alias global del contrato o por inyección. Al salir del ámbito vuelve a aplicarse la resolución global.
- Volver a registrar una clase borra el singleton de ese contrato de la caché. Los alias existentes siguen resolviendo ese contrato aunque el registro nuevo omita `alias`. Reutilizar un alias con `override=True` puede redirigirlo a otro contrato. Un objeto ya guardado en el ámbito activo sigue disponible allí hasta que se reemplace o termine el ámbito.
- `bound` consulta los registros vigentes y las entradas del ámbito activo. Puede devolver `True` para un registro `scoped` fuera de un ámbito y `False` para una clase sin registrar o para el contrato de un proveedor diferido pendiente de registrar.

```python
import asyncio

from orionis.container.container import Container


class ReportStore:
    pass


class LifetimeContainer(Container):
    pass


async def main() -> None:
    container = LifetimeContainer()
    container.transient(None, ReportStore, alias=" report-store ")
    assert await container.make("report-store") is not await container.make(ReportStore)

    container.singleton(None, ReportStore, override=True)
    shared = await container.make(ReportStore)
    assert await container.make("report-store") is shared

    async with container.beginScope():
        local = ReportStore()
        container.instance(ReportStore, local)
        assert await container.make("report-store") is local

    assert await container.make("report-store") is shared


asyncio.run(main())
```

`make` reenvía los argumentos del llamador cuando construye un objeto. Si reutiliza una instancia de la caché o una instancia aportada, devuelve ese mismo objeto. Pasa un argumento explícito al consumidor o usa `build` cuando necesites un objeto nuevo con otros argumentos de constructor.

## Invocar una función o un método con inyección

`invoke` recibe una función, lambda o método de Python. `call` busca por nombre un atributo invocable en un objeto existente y aplica la misma resolución de dependencias. Ambos esperan las funciones que Python reconoce como corutinas. Una función síncrona devuelve su resultado tal cual. Si ese resultado es un objeto que admite `await`, espéralo por separado. La introspección rechaza las funciones integradas, los objetos `functools.partial` y las instancias invocables habituales. Pasa una función de Python que los envuelva o un método enlazado para usar la inyección.

Después de resolver las dependencias, el contenedor instancia las clases mediante la construcción normal de Python. Para inicialización asíncrona, espera un método de inicialización o una fábrica explícita y registra con `instance` el objeto ya preparado. En una aplicación, [`boot` de un proveedor](providers-and-facades.md) puede coordinar la inicialización asíncrona después del registro.

### Cómo se resuelven los parámetros omitidos

1. Los valores posicionales y por palabra clave tienen prioridad, incluido `None` cuando se pasa explícitamente. El contenedor resuelve solo los parámetros omitidos. Reenvía los valores restantes a `*args` y `**kwargs` si la función los acepta. Si una palabra clave coincide con un parámetro exclusivamente posicional, `**kwargs` puede capturarla. En otro caso, Python la rechaza.
2. La introspección usa como clave la clase de la anotación disponible en tiempo de ejecución para un parámetro obligatorio. Si hay un valor predeterminado, la clave es el tipo de ese valor. Una instancia registrada bajo ese tipo puede tener prioridad sobre el valor declarado. En `service: Service | None = None`, el valor predeterminado da `NoneType` como clave.
3. Un parámetro omitido, sin valor predeterminado y con una anotación directa de una subclase de `msgspec.Struct`, incluidos los esquemas de Orionis, se valida a partir del cuerpo que devuelve `Request.data()`. El kernel de HTTP guarda el `Request` actual en su ámbito para que el contenedor pueda resolverlo. Pasar el esquema explícitamente evita que en este paso se resuelva la solicitud y se valide el valor. Consulta la [guía de validación de esquemas](../../../schemas/docs/es/README.md) y el [ciclo de vida de la solicitud HTTP](../../../http/docs/es/request-lifecycle.md).
4. Para el resto de los parámetros omitidos, el contenedor usa un registro local o global cuando existe. Esto incluye instancias de tipos integrados como `int`. Si no hay un registro aplicable, usa el valor predeterminado o intenta construir la clase concreta anotada. Pasa explícitamente los valores obligatorios de tipos integrados o sin anotación, o declara un valor predeterminado cuando corresponda.

Un parámetro omitido puede activar un proveedor diferido cuyo servicio declarado coincide con el tipo usado como clave. Pasar el parámetro explícitamente evita resolverlo a través del proveedor.

Mantén disponibles en tiempo de ejecución los nombres de las dependencias, incluso si usas referencias adelantadas o `from __future__ import annotations`. Una referencia sin resolver provoca `TypeError` si el contenedor necesita ese argumento. Una cadena con un alias sirve como clave de `make`. En una anotación, una cadena es una referencia adelantada de Python. Para la inyección automática, anota el parámetro directamente con una clase. Los metadatos de una unión, un tipo genérico o `Annotated` carecen de un mecanismo para elegir una implementación o un alias. Para un alias concreto, resuélvelo con `await container.make(alias)` y pasa el objeto explícitamente.

### Inspeccionar e invocar una función

Usa `ReflectDependencies(fn).callableSignature()` para inspeccionar los metadatos de dependencias. `ReflectionCallable(fn).getSignature()` devuelve el `inspect.Signature` de Python. El contenedor guarda los planes de introspección en caché y en cada invocación resuelve las dependencias con los registros y el ámbito vigentes. Consulta la [referencia de introspección](../../../introspection/docs/es/dependencies-and-discovery.md).

```python
import asyncio

from orionis.container.container import Container
from orionis.introspection.dependencies.reflection import ReflectDependencies


class Formatter:
    def format(self, value: int) -> str:
        return f"value={value}"


def render(value: int, *, formatter: Formatter) -> str:
    return formatter.format(value)


class ReportController:
    async def show(self, formatter: Formatter, value: int = 7) -> str:
        return formatter.format(value)


class InvocationContainer(Container):
    pass


async def main() -> None:
    container = InvocationContainer()
    container.singleton(None, Formatter)
    signature = ReflectDependencies(render).callableSignature()
    assert signature.ordered["formatter"].is_keyword_only

    assert await container.invoke(render, 5) == "value=5"
    assert await container.call(ReportController(), "show") == "value=7"
    assert await container.call(ReportController(), "show", value=9) == "value=9"


asyncio.run(main())
```

## Diagnosticar errores

| Excepción | Causa habitual |
| --- | --- |
| `ValueError` | Registro duplicado sin `override=True`, alias vacío, alias en `instance` dentro de un ámbito o alias desconocido tras consultar los proveedores diferidos. |
| `TypeError` | Tipos de registro incompatibles, destino no apto para construcción o invocación, o parámetro obligatorio que el contenedor no puede resolver. |
| `RuntimeError` | Resolución de un registro `scoped` sin un ámbito activo. |
| `AttributeError` | `call` no encuentra el método indicado. Un atributo no invocable provoca `TypeError`. |
| `CircularDependencyException` | Al resolver los parámetros de un constructor, se vuelve a una clase que el mismo contenedor ya está construyendo en esa cadena de resolución. |

Las excepciones de la función invocada, el proveedor diferido, el análisis de la solicitud o el validador del esquema pueden propagarse al llamador.

```python
import asyncio

from orionis.container.container import Container
from orionis.container.exceptions import CircularDependencyException


class First:
    def __init__(self, second: "Second") -> None:
        self.second = second


class Second:
    def __init__(self, first: First) -> None:
        self.first = first


class CycleContainer(Container):
    pass


async def main() -> None:
    try:
        await CycleContainer().build(First)
    except CircularDependencyException:
        print("cycle detected")
    else:
        raise AssertionError("Expected a circular dependency error")


asyncio.run(main())
```

Referencias · [contenedor](../../container.py) · [metadatos de registro](../../entities/binding.py) · [planes de invocación](../../entities/invocation.py) · [pruebas de resolución](../../../../tests/container/test_resolution_regressions.py) · [pruebas de argumentos explícitos](../../../../tests/container/test_explicit_injection.py).

[Volver al índice del módulo](README.md).
