# Declarar schemas y convertir datos

[Manual](README.md) · [English](../en/declaring-schemas.md)

Ejecuta los ejemplos de `Profile` en orden dentro del mismo módulo. `Validator`
es el alias de la utilidad de validación, distinta de la clase base de declaración.

Ejecuta los ejemplos con `asyncio.run` como scripts. Si ya existe un bucle en ejecución, usa `await` con la función del ejemplo.

## Inicio rápido

```python
from orionis.schemas import Schema
from orionis.schemas.constraints import GreaterThanOrEqual, MaxLength, MinLength
from orionis.schemas.fields import Field


class Profile(Schema):
    name: Field[str, MinLength(2), MaxLength(80)]
    age: Field[int, GreaterThanOrEqual(18)]
    newsletter: bool = False


profile = Profile(name="Ada", age=36)
assert profile.toDict() == {"name": "Ada", "age": 36, "newsletter": False}
```

## Conceptos principales

### Schema y Field

`Schema` ofrece almacenamiento compacto y `toDict()`. `Field` es `typing.Annotated`, no descriptor runtime: `Field[str, MinLength(2)]` conserva `str` y adjunta metadata. `Choice`, `Nullable`, `AnyOf`, `Constant`, `Alias` y `Static` son aliases legibles de typing estándar.

Se admiten las anotaciones diferidas de Python 3.14, las anotaciones de texto de
`from __future__ import annotations` y los mapas explícitos `__annotations__`.
Los nombres referenciados deben estar disponibles al evaluar las anotaciones.

| Alias | Equivalente | Uso |
| --- | --- | --- |
| `Field` | `Annotated` | Adjuntar constraints, reglas y metadatos al tipo de un campo. |
| `Choice` | `Literal` | Admitir únicamente los valores literales enumerados. |
| `Nullable` | `Optional` | Permitir `None`; el campo sigue siendo obligatorio si no tiene default. |
| `AnyOf` | `Union` | Admitir tipos alternativos compatibles con `msgspec`. |
| `Constant` | `Final` | Indicar intención a las herramientas de tipos; no valida ni impide asignaciones en ejecución. |
| `Alias` | `TypeAlias` | Declarar aliases de tipos reutilizables. |
| `Static` | `ClassVar` | Declarar un atributo de clase que no pertenece al payload. |

Este programa utiliza los siete aliases. El alias de tipo y la constante se declaran a nivel de módulo; `Constant` no se usa como tipo de un campo del schema:

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.constraints import MinLength
from orionis.schemas.exceptions import ValidationException
from orionis.schemas.fields import (
    Alias,
    AnyOf,
    Choice,
    Constant,
    Field,
    Nullable,
    Static,
)
from orionis.schemas.validator import Schema as Validator

DisplayName: Alias = Field[str, MinLength(2)]
DEFAULT_PAGE_SIZE: Constant[int] = 20


class Search(Schema):
    name: DisplayName
    reference: AnyOf[int, str]
    note: Nullable[str]
    priority: Choice["low", "normal", "high"] = "normal"
    page_size: int = DEFAULT_PAGE_SIZE
    source: Static[str] = "web"


class OptionalNote(Schema):
    note: Nullable[str] = None


async def main() -> None:
    search = await Validator.validate(
        {
            "name": "Ada",
            "reference": 42,
            "note": None,
            "page_size": 50,
        },
        Search,
    )
    assert search.reference == 42
    assert search.note is None
    assert search.priority == "normal"
    assert search.page_size == 50  # Constant no obliga a utilizar 20.
    assert Search.source == "web"
    assert "source" not in search.toDict()
    assert (await Validator.validate({}, OptionalNote)).note is None

    alternate = await Validator.validate(
        {
            "name": "Ada",
            "reference": "INV-42",
            "note": "Urgent",
        },
        Search,
    )
    assert alternate.reference == "INV-42"

    for invalid in (
        {"name": "A", "reference": 42, "note": None},
        {"name": "Ada", "reference": [], "note": None},
        {"name": "Ada", "reference": 42},
        {"name": "Ada", "reference": 42, "note": None, "priority": "urgent"},
    ):
        try:
            await Validator.validate(invalid, Search)
        except ValidationException:
            pass
        else:
            raise AssertionError("invalid search accepted")


asyncio.run(main())
```

`AnyOf[int, str]` permite distinguir ambos tipos. No todas las uniones admitidas por las herramientas de tipos son convertibles con `msgspec`; por ejemplo, `AnyOf[str, bytes]` no es una alternativa compatible. Para comprobar valores concretos use `Choice`, no `Constant`. Para datos opcionales que puedan omitirse combine `Nullable[T]` con `= None`.

`toDict()` convierte recursivamente las instancias anidadas de `Schema` y de `msgspec.Struct` en diccionarios, incluso dentro de valores de diccionarios, listas y tuplas. Conserva los nombres de campos de Python, las claves de diccionarios y los tipos lista/tupla; los demás valores hoja, como objetos `datetime` y `Decimal`, permanecen sin cambios. La conversión no modifica la instancia original ni sus contenedores.

### Constraints estructurales

`GreaterThan`, `GreaterThanOrEqual`, `LessThan`, `LessThanOrEqual`, `MultipleOf`, `Pattern`, `MinLength`, `MaxLength`, `TimezoneAware` y `TimezoneNaive` compilan al descriptor de conversión. Combinaciones duplicadas, incompatibles, imposibles o inválidas fallan al crear la clase.

`Pattern` busca una coincidencia y no añade anclas. Especifica una expresión
anclada cuando deba coincidir la entrada completa.

También se compilan dentro de anotaciones de colecciones y uniones compatibles. `list[Field[int, GreaterThanOrEqual(1)]]` restringe cada elemento; `Field[list[int], MinLength(1)]` restringe el tamaño de la lista. Para un número nullable, coloque `Nullable` alrededor del tipo restringido: `Nullable[Field[int, GreaterThanOrEqual(1)]]`, no `Field[Nullable[int], GreaterThanOrEqual(1)]`.

Este programa independiente comprueba colecciones, `None` y varios fallos sobre un mismo valor:

```python
import asyncio

from orionis.schemas import Schema
from orionis.schemas.constraints import GreaterThanOrEqual, MultipleOf
from orionis.schemas.exceptions import ValidationException
from orionis.schemas.fields import Field, Nullable
from orionis.schemas.validator import Schema as Validator


class Quantities(Schema):
    items: list[Field[int, GreaterThanOrEqual(1), MultipleOf(2)]]
    limit: Nullable[Field[int, GreaterThanOrEqual(1), MultipleOf(2)]]


async def main() -> None:
    result = await Validator.validate({"items": [2, 4], "limit": None}, Quantities)
    assert result.items == [2, 4]
    assert result.limit is None

    try:
        await Validator.validate({"items": [-1, 0], "limit": -1}, Quantities)
    except ValidationException as error:
        codes = {
            field: {detail["rule"] for detail in details}
            for field, details in error.errors.items()
        }
        assert codes == {
            "items[0]": {"ge", "multiple_of"},
            "items[1]": {"ge"},
            "limit": {"ge", "multiple_of"},
        }
        print(error.error())
    else:
        raise AssertionError("Expected invalid quantities.")


asyncio.run(main())
```

El valor `-1` produce dos fallos en su campo; `0` sólo incumple el mínimo. `limit` sigue siendo obligatorio aunque admita `None`. Las reglas `Rule` internas, como `list[Field[str, Email()]]`, se rechazan con `TypeError` al declarar el schema: para reglas por elemento use un schema hijo con `email: Field[str, Email()]`; una regla en el `Field` exterior de la lista comprueba la colección completa.

### Coerción opcional

Los campos siguen siendo estrictos salvo que su anotación incluya `Coerce()` de `orionis.schemas.metadata`. El marcador deduce el tipo destino de la anotación y convierte la entrada antes de los constraints y las reglas de aplicación:

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.constraints import GreaterThan
from orionis.schemas.metadata import Coerce
from orionis.schemas.validator import Schema as Validator


class QuantityInput(Schema):
    quantity: Field[int, Coerce(), GreaterThan(0)]


async def check_quantity() -> None:
    payload = {"quantity": "12"}
    quantity = await Validator.validate(payload, QuantityInput)
    assert quantity.quantity == 12
    assert type(quantity.quantity) is int
    assert payload == {"quantity": "12"}


asyncio.run(check_quantity())
```

`"0"` se convierte en `0` y falla `GreaterThan(0)`. Valores incompatibles como `"abc"`, `""`, `"1.5"` y `None` conservan errores de tipo: nunca se truncan ni se sustituyen por cero. La conversión sigue los formatos nativos no estrictos, no constructores Python arbitrarios: por ejemplo, `"0012"` se rechaza y `"false"` se convierte en `False` para un destino booleano.

Use `list[Field[int, Coerce()]]` para marcar elementos individuales. Un marcador sobre una colección o un schema anidado habilita la coerción de sus valores y campos descendientes. Las claves de diccionario y los campos hermanos sin marcar siguen siendo estrictos. Los tipos nullable conservan `None`; los campos obligatorios ausentes siguen ausentes. Las ramas de unión ya compatibles conservan su tipo.

El orden de la metadata no cambia las fases: primero coerción, después tipos y constraints, y luego reglas con valores tipados. Los mismos valores preparados se usan para recopilar todos los errores, incluidas rutas anidadas y mensajes personalizados. Los contenedores originales no se modifican.

La coerción se ejecuta mediante `await Validator.validate(...)`, no por construcción directa ni por `msgspec.convert` directo. También se aplica al validar ese schema como respuesta; deje los campos de salida sin marcar o use un schema de salida separado si necesita salidas estrictas.

Usa [reglas de aplicación](application-rules.md) para comprobar valores
tipados o campos hermanos. Usa [metadatos](constraints-and-reference.md)
para documentar campos o personalizar mensajes. Ninguna de estas declaraciones
convierte el constructor en un validador.

## Ejemplos

### Convertir y validar mapping no confiable

```python
# Requiere la clase Profile de «Inicio rápido».
import asyncio
from orionis.schemas.validator import Schema as Validator


async def check_profile() -> None:
    profile = await Validator.validate(
        {"name": "Grace", "age": 37, "newsletter": True},
        Profile,
    )
    assert isinstance(profile, Profile)
    assert profile.newsletter is True


asyncio.run(check_profile())
```


### Inspeccionar fallos agrupados

```python
# Requiere la clase Profile de «Inicio rápido».
import asyncio
from orionis.schemas.exceptions import ValidationException
from orionis.schemas.validator import Schema as Validator


async def check_invalid_profile() -> None:
    try:
        await Validator.validate({"name": "x", "age": 12}, Profile)
    except ValidationException as exception:
        assert set(exception.errors) == {"name", "age"}
        assert len(exception.failures) == 2
        assert exception.errors["name"][0]["rule"] == "min_length"
        payload = exception.error()
        assert payload["message"]
    else:
        raise AssertionError("invalid profile was accepted")


asyncio.run(check_invalid_profile())
```


### Esperar validación async

```python
import asyncio
from orionis.schemas.validator import Schema as Validator


async def example() -> None:
    profile = await Validator.validate({"name": "Lin", "age": 21}, Profile)
    assert profile.name == "Lin"


asyncio.run(example())
```


### Usar parámetros schema con invocación del contenedor

En un controlador HTTP registrado, el contenedor valida los datos de la
petición antes de llamar al método. La respuesta siguiente serializa sus
campos explícitamente; consulta [entrada frente a salida](validation-and-errors.md).

```python
from orionis.http import JSONResponse, Response


async def store_profile(payload: Profile) -> Response:
    return JSONResponse({"profile": payload.toDict()}, status_code=201)
```

## Configuración

El paquete no tiene configuración global ni variables de entorno. Cada constraint/regla se declara en el campo. Reglas de I/O llevan parámetros propios—por ejemplo `Unique(table, column, connection=...)`—y consumen servicios ya configurados.

## Fuentes y siguientes pasos

[schema.py](../../schema.py) · [compiler.py](../../compiler.py) · [validator.py](../../validator.py) · [fields.py](../../fields.py)

[Volver al índice del módulo](README.md).
