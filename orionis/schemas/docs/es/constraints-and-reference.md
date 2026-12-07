# Constraints, metadatos y referencia

[Manual](README.md) · [English](../en/constraints-and-reference.md)

## API pública

`from orionis.schemas import Schema` es el único export raíz. APIs avanzadas son explícitas:

- `orionis.schemas.fields`: `Field`, `Choice`, `Nullable`, `AnyOf`, `Constant`, `Alias`, `Static`.
- `orionis.schemas.constraints`: constraints estructurales y reglas incluidas.
- `orionis.schemas.metadata`: `Coerce`, `Title`, `Description`, `Examples`, `ExtraJsonSchema`, `Extra`, `Message` y la base de marcadores `DocumentMetadata`.
- `orionis.schemas.validator.Schema`: utilidad estática asíncrona `validate(payload, schema)`; use alias `Validator` y espere siempre con `await`.
- `orionis.schemas.rule.Rule`: base de reglas personalizadas con `validate(field, value, instance)` asíncrono.
- `orionis.schemas.exceptions.ValidationException`: `failures`, `failure`, `errors`, `message` y `error()`.
- `orionis.schemas.entities.failure.ValidationFailure(field, rule, message)`: registro inmutable; `toDict()` devuelve esas tres claves. Importa desde su módulo de definición, no desde `orionis.schemas.entities`.

La fachada `Schema` de `orionis.support.facades` gestiona **DDL de base de
datos**; no declara esquemas de entrada ni los valida. La utilidad de
validación recibe un payload Python y una **clase de esquema**: no analiza
texto JSON ni espera una instancia o una lista de reglas como segundo argumento.

## Restricciones estructurales

Importa estos constructores desde `orionis.schemas.constraints`. Todos
admiten, además, el argumento solo por nombre `message=None`. Se compilan
como metadatos nativos; no son instancias de `Rule` con método `enforce()`.

| Constructor | Código de fallo | Comprobación |
| --- | --- | --- |
| `GreaterThan(value)` / `GreaterThanOrEqual(value)` | `gt` / `ge` | Límite numérico inferior exclusivo / inclusivo. |
| `LessThan(value)` / `LessThanOrEqual(value)` | `lt` / `le` | Límite numérico superior exclusivo / inclusivo. |
| `MultipleOf(value)` | `multiple_of` | Divisibilidad por un número positivo. |
| `MinLength(value)` / `MaxLength(value)` | `min_length` / `max_length` | Longitud mínima / máxima inclusiva y no negativa para un tipo compatible. |
| `Pattern(regex)` | `pattern` | Busca una coincidencia en la cadena; usa anclas para exigir coincidencia completa. |
| `TimezoneAware()` / `TimezoneNaive()` | `tz_aware` / `tz_naive` | Exige / prohíbe zona horaria en un tipo temporal compatible. |

Usa un único límite inferior y otro superior. Solo pueden ser iguales si
ambos son inclusivos. Marcadores estructurales duplicados, rangos
invertidos, divisores no positivos, longitudes negativas y marcadores
horarios contradictorios son errores de declaración (`MetadataConflictError`,
un `ValueError` de `orionis.schemas.compiler`), no fallos de entrada.
`msgspec` también determina la compatibilidad con el tipo. Para restringir
elementos o una rama nullable, aplica `Field` al elemento o a esa rama;
para reglas ejecutables consulta [dónde declararlas](declaring-schemas.md).

## Conversión, documentación y mensajes

| Marcador (`orionis.schemas.metadata`) | Significado |
| --- | --- |
| `Coerce()` | Activa la preparación del tipo anotado, incluidos los valores descendientes si marca una colección o esquema. No convierte claves de diccionario. |
| `Message(text)` | Sustituye el mensaje de tipo incompatible en esa anotación, no el de campo ausente ni el de una regla. |
| `Title(value)` / `Description(value)` | Añaden cadenas de documentación del campo para generar esquemas. |
| `Examples(values)` | Lista de valores de ejemplo para la generación del esquema. |
| `ExtraJsonSchema(data)` | Añade propiedades al JSON Schema generado. Una propiedad documental no es un predicado ejecutable. |
| `Extra(data)` | Adjunta metadatos de la aplicación sin añadir un campo al payload. |

Por ejemplo, `Field[str, MinLength(2, message="Too short"), Message("Text required")]`
usa mensajes distintos para `"x"` y `42`, sin cambiar sus códigos. Generar
JSON Schema no es validar: un cliente que lee el esquema generado no ejecuta
automáticamente las reglas Python de la aplicación.

## Estructura del módulo

| Ruta | Responsabilidad |
|---|---|
| `schema.py` | `Schema`, metaclase PEP 649, constraints y calentamiento de planes. |
| `fields.py` | Aliases legibles de typing. |
| `constraints.py`, `compiler.py` | Metadata estructural y compilación segura. |
| `rule.py`, `rules/` | Validación asíncrona con predicados puros o I/O nativo. |
| `validator.py`, `rules_executor.py` | Conversión y ejecución anidada cacheada. |
| `coercion.py` | Normalización opcional sin modificar el payload, antes de constraints y reglas. |
| `failure_collector.py`, `exception_parser.py` | Recuperación multicausa y mensajes. |
| `constraint_plan.py` | Planes de constraints independientes para enumerar fallos cuando la conversión falla. |
| `instance_payload.py` | Expansión de instancias existentes para validar respuestas sin omitir defaults ni convertir hojas a JSON. |
| `metadata.py`, `meta/` | Metadata de coerción, documental y de validación. |
| `entities/failure.py`, `exceptions/validation.py` | Fallos inmutables y excepción agrupada. |

## Fuentes y siguientes pasos

[constraints.py](../../constraints.py) · [metadata.py](../../metadata.py) · [rule.py](../../rule.py)

[Volver al índice del módulo](README.md).
