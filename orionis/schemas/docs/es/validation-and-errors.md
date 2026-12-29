# Validación, errores e integración

[Manual](README.md) · [English](../en/validation-and-errors.md)

## Integración con Orionis

Para inyectar un parámetro de esquema, el contenedor espera `request.data()`
y valida esos datos contra la clase antes de llamar al controlador. Ante
entrada inválida, [HTTP](../../../http/docs/es/requests-and-validation.md)
responde `422` con errores estructurados a clientes JSON/AJAX; un formulario
de navegador puede recibir una redirección `302` con errores en sesión.
[Realtime](../../../realtime/docs/es/hubs-and-methods.md) aplica reglas al
vincular argumentos remotos y [MCP](../../../mcp/docs/es/servers-and-tools.md)
valida entradas tipadas y salidas estructuradas, incluidos resultados en
streaming. Cada integración controla la respuesta de transporte; el validador
no devuelve respuestas HTTP.

El kernel HTTP valida cada `Schema` devuelto directamente antes de generar
el JSON, incluidas las instancias modificadas y anidadas. El estado predeterminado
es 200. Para cambiarlo, añadir cabeceras o programar una tarea en segundo plano,
importa `response` desde `orionis.http` y usa
[`return response.schema(result, status_code=201)`](../../../http/docs/es/responses.md)
en el controlador. El método conserva la instancia y su tipo. Una salida
inválida produce un error de servidor (`500`) sin aplicar las opciones indicadas.
La anotación de retorno por sí sola no convierte un diccionario en un esquema.
Envolver la instancia en `JSONResponse` omite la validación automática de salida.

La metadata documental alimenta compiladores JSON Schema/OpenAPI sin formar parte de la validación de instancia.

## Errores y casos límite

- Campos obligatorios ausentes, valores incompatibles y límites producen `ValidationException` bajo `Validator`.
- `msgspec.convert` directo lanza `msgspec.ValidationError`, no la excepción agrupada.
- Construcción directa no ejecuta todo el pipeline no confiable.
- Las instancias existentes de schemas o `msgspec.Struct` dentro de mapas y colecciones de entrada se revalidan incluso sin `Coerce()`, sin modificar los originales.
- El orden de reglas sigue metadata; se acumulan fallos del mismo campo, de otros campos y de schemas anidados.
- Un límite incumplido no impide ejecutar otras restricciones ni reglas si el valor se pudo convertir a su tipo base. Un tipo incompatible impide ejecutar sus reglas de valor.
- `Message` cubre tipo, no toda regla; use `message=` en la regla exacta.
- `ActiveUrl` usa red; `Unique` usa database; reglas de archivo/imagen requieren upload compatible.
- Metadata conflictiva falla al declarar la clase.

`ValidationException` acepta un `ValidationFailure` o una secuencia de fallos.
Conserva un resumen explícito, incluso si es un string vacío. Sin ese resumen,
usa el primer fallo y cuenta todos los restantes, aunque varios pertenezcan al
mismo campo. `failure` es la primera entidad y `failures` es una tupla inmutable.

La firma es `ValidationException(failures, message=None)`. Con una secuencia
vacía, `failure` vale `None`, `failures` es `()`, `errors` es `{}` y el resumen
predeterminado es `"The given data was invalid."`. `error()` devuelve
`{"message": ..., "errors": ...}`. Para tomar decisiones en un cliente, usa
el código `rule`, no el texto del resumen ni su traducción. Un error de tipo
en la raíz puede tener la ruta `""`: no todo fallo identifica un campo.

### Nombres de entrada frente a atributos de Python

La validación usa los nombres y la representación codificados de la clase
(incluidos `rename`, tags y `array_like=True`). Al revalidar una instancia
se expanden **también los campos con valores predeterminados**, incluso con
`omit_defaults`. En cambio, `toDict()` usa los nombres Python; su salida no
es necesariamente una entrada válida para el mismo esquema:

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.constraints import GreaterThan
from orionis.schemas.fields import Field
from orionis.schemas.validator import Schema as Validator


class Stock(Schema, rename="camel"):
    on_hand: Field[int, GreaterThan(0)]


async def check_stock():
    stock = await Validator.validate({"onHand": 3}, Stock)
    assert stock.toDict() == {"on_hand": 3}
    assert (await Validator.validate(stock, Stock)).on_hand == 3


asyncio.run(check_stock())
```

## Rendimiento y concurrencia

Los planes de reglas se comparten por clase en un LRU local al proceso
de hasta 1.024 entradas. Los planes expulsados pueden reconstruirse; la
compilación se serializa y la preparación recursiva está protegida.

Metadata estructural y planes se compilan al crear la clase y cachean por tipo. Las entradas planas sin `Coerce()` usan conversión nativa sin recorrer un plan de coerción. Las instancias anidadas existentes se preparan para volver a validarlas. Los campos marcados se normalizan primero con un plan de recorrido cacheado y acotado; el payload preparado se usa tanto para validar como para recopilar fallos. La inspección detallada de errores se reserva para entradas rechazadas.

Los planes se comparten por clase; no guarde datos de una solicitud en las instancias de reglas. Las reglas asíncronas preservan loop/transacción. Espere siempre `validate`, incluso en schemas sin reglas de I/O. Cada regla implementa `async def enforce`; use allí I/O asíncrono nativo para no bloquear el loop. Los checks puros no necesitan hilos auxiliares. Los tipos y constraints se verifican con el motor nativo de `msgspec`; las reglas Python y las consultas externas conservan su coste propio.

## Compatibilidad

Los schemas son `msgspec.Struct` y pueden codificarse con codecs compatibles. Las declaraciones admiten anotaciones diferidas de Python 3.14, anotaciones de texto y mapas explícitos de anotaciones. Use metadata Orionis en vez de construir `msgspec.Meta` para conservar mensajes/documentación consistentes.

En el límite exterior de un programa síncrono usa `asyncio.run(main())`;
dentro de un loop activo espera directamente la validación. Cancelar una
consulta de validación a la base de datos propaga la cancelación en lugar
de producir un error de campo.

## Reglas dentro de colecciones de schemas

Las reglas del schema hijo se ejecutan tanto en campos anidados directos como en schemas dentro de listas, valores de diccionarios, tuplas, sets y frozensets, incluidas colecciones anidadas, valores opcionales y aliases compatibles como `Sequence` y `Mapping`. Son comprobaciones de Orionis adicionales a la conversión de tipos y los constraints estructurales compilados de msgspec; no hace falta validar manualmente cada elemento.

```python
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.rules import Email


class Contact(Schema):
    email: Field[str, Email()]


class Accounts(Schema):
    contacts: list[Contact]
    by_name: dict[str, Contact]
```

La validación rechaza un correo inválido del hijo con la ruta `contacts[0].email` o `by_name['primary'].email`. El anidamiento directo conserva rutas como `contact.email`. Las claves de diccionario usan su `repr` de Python, de modo que la puntuación de una clave sigue formando parte de ella.

Si un campo o elemento falla la conversión, se siguen esperando las reglas de sus hermanos convertidos correctamente, incluidos los campos válidos de un hijo convertido parcialmente. Si solo fallan constraints y el tipo base es válido, también se ejecutan las reglas del propio campo. El valor con tipo incompatible no ejecuta sus propias reglas. Los constraints de la colección se conservan junto a los fallos de sus hijos. Las reglas entre campos reciben la instancia del hijo, o un namespace con los atributos convertidos y valores predeterminados disponibles en el camino de error, no la colección padre.

## Validar una orden con registros anidados

El siguiente programa es independiente. Declara el formato de entrada, transforma un diccionario externo y solo utiliza la instancia después de validar. `forbid_unknown_fields=True` es una opción de `msgspec.Struct` que la metaclase de Orionis transmite; sin esa opción, los campos desconocidos no se rechazan de forma predeterminada. Una anotación opcional no crea un valor por defecto: usa `= None` si el cliente puede omitir el campo.

La conversión y los constraints estructurales ocurren antes de las reglas de aplicación. Una conversión fallida recoge errores y espera las reglas de campos y elementos con tipos compatibles. No se ejecutan reglas sobre un valor que no se convirtió a su tipo base declarado.

Los detalles se agrupan en `exception.errors`: cada campo contiene una lista de objetos `{"rule": "ge", "message": "..."}`. `rule` identifica el constraint o el `__code__` de la regla personalizada; no se deduce del mensaje. La lista completa de entidades está en `exception.failures`, `exception.failure` conserva el primer fallo y `exception.error()` ofrece el cuerpo serializable. El resumen usa el primer mensaje y añade `(and N more errors)` contando fallos, aunque varios pertenezcan al mismo campo. Los errores de formularios guardados en sesión conservan listas de mensajes para las plantillas.

El flujo HTTP y el contenedor eligen la entrada y esperan `validate`; este programa valida explícitamente para ser reproducible fuera de un servidor.

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.constraints import GreaterThan, MinLength
from orionis.schemas.rules import Email
from orionis.schemas.validator import Schema as Validator
from orionis.schemas.exceptions import ValidationException


class Line(Schema):
    sku: Field[str, MinLength(3)]
    quantity: Field[int, GreaterThan(0)]


class Order(Schema, forbid_unknown_fields=True):
    email: Field[str, Email()]
    lines: Field[list[Line], MinLength(1)]
    note: str | None = None


async def main() -> None:
    order = await Validator.validate(
        {
            "email": "ada@example.com",
            "lines": [{"sku": "BK-1", "quantity": 2}],
        },
        Order,
    )
    assert order.lines[0].quantity == 2
    assert order.note is None
    try:
        await Validator.validate(
            {
                "email": "ada@example.com",
                "lines": [{"sku": "BK-1", "quantity": 0}],
            },
            Order,
        )
    except ValidationException as error:
        assert error.failures
        assert error.error()["errors"] == error.errors
        assert error.errors["lines[0].quantity"][0]["rule"] == "gt"
    else:
        raise AssertionError("invalid order accepted")


asyncio.run(main())
```

### Varios errores del mismo campo

Este programa produce cuatro errores en dos campos y utiliza los mensajes declarados:

```python
import asyncio
from orionis.schemas import Schema
from orionis.schemas.constraints import Email, GreaterThanOrEqual, MinLength, MultipleOf
from orionis.schemas.exceptions import ValidationException
from orionis.schemas.fields import Field
from orionis.schemas.validator import Schema as Validator


class Purchase(Schema):
    quantity: Field[
        int,
        GreaterThanOrEqual(1, message="Quantity must be positive."),
        MultipleOf(2, message="Quantity must be even."),
    ]
    email: Field[
        str,
        MinLength(5, message="Email is too short."),
        Email(message="Email is invalid."),
    ]


async def main() -> None:
    try:
        await Validator.validate({"quantity": -3, "email": "x"}, Purchase)
    except ValidationException as error:
        assert error.message == "Quantity must be positive. (and 3 more errors)"
        assert error.errors["quantity"] == [
            {"rule": "ge", "message": "Quantity must be positive."},
            {"rule": "multiple_of", "message": "Quantity must be even."},
        ]
        assert [detail["rule"] for detail in error.errors["email"]] == [
            "min_length",
            "email",
        ]
    else:
        raise AssertionError("invalid purchase accepted")


asyncio.run(main())
```

## Fuentes y siguientes pasos

[validator.py](../../validator.py) · [validation.py](../../exceptions/validation.py) · [rules_executor.py](../../rules_executor.py)

[Volver al índice del módulo](README.md).
