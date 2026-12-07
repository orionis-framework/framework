# Tipos y restricciones del esquema

[Índice del ORM](README.md) | [Referencia de API](api-reference.md) | [English](../en/schema-and-type-reference.md)

Los tipos de columna de Orionis construyen objetos `ColumnDefinition`.
Database los compila para el dialecto de destino. Estas declaraciones
describen el almacenamiento; no son esquemas de validación de peticiones.
Consulta [modelos](models-and-attributes.md) y
[creación de tablas](../../../database/docs/es/schema.md).

## Elegir tipos de columna

Los siguientes tipos se importan desde `orionis.orm` o `orionis.orm.schema.types`. Los parámetros opcionales relevantes aparecen entre paréntesis; los flags indicados con `=` son valores predeterminados.

| Familia | Tipos y opciones |
|---|---|
| Enteros genéricos | `Integer()`, `BigInteger()`, `SmallInteger()` |
| Booleanos | `Boolean(*, create_constraint=False, name=None)` |
| Texto | `String(length=255, collation=None)`, `Text(length=None, collation=None)` |
| Unicode | `Unicode(length=None, collation=None)`, `UnicodeText(length=None, collation=None)` |
| Fechas | `Date()`, `Time()`, `DateTime(*, timezone=False)` |
| Identidad UUID | `Uuid(*, as_uuid=True, native_uuid=True)` |
| Binarios | `LargeBinary(length=None)` |
| Números decimales | `Numeric(precision=None, scale=None, decimal_return_scale=None, *, asdecimal=True)` |
| Flotantes | `Float(precision=None, *, asdecimal=False, decimal_return_scale=None)`, `Double(...)` con las mismas opciones |
| Enumeración | `Enum(*enums, name=None, create_constraint=False, native_enum=True, length=None, validate_strings=False)` |
| Intervalo | `Interval(*, native=True, second_precision=None, day_precision=None)` |
| Objetos Python | `PickleType(protocol=5, pickler=None, impl=None)` |

Por ejemplo, `Numeric(12, 2)` expresa precisión y escala decimal; evita
usar flotantes para comparar importes con exactitud. `asdecimal` elige
resultados decimales o flotantes. Las longitudes validadas admiten enteros
positivos o `None`. `Enum` requiere al menos un valor. Las enumeraciones
nativas y las restricciones booleanas necesitan soporte del motor.
`timezone=True` solicita almacenamiento con desplazamiento donde el
motor lo admite; no cambia la zona horaria de la aplicación.

`PickleType` existe, pero la deserialización pickle requiere datos confiables; no lo uses para contenido que un tercero pueda modificar. El serializer de colas no utiliza este tipo.

## Tipos SQL explícitos

La familia `Strict` nombra variantes SQL concretas. No significa validación estricta de entrada Python ni garantía universal de portabilidad.

| Familia | Tipos |
|---|---|
| Enteros | `StrictInt()`, `StrictBigInt()`, `StrictSmallInt()` |
| Texto SQL | `StrictChar`, `StrictVarChar`, `StrictNChar`, `StrictNVarChar`, `StrictClob` |
| Binarios SQL | `StrictBinary`, `StrictVarBinary`, `StrictBlob` |
| Numéricos SQL | `StrictReal`, `StrictDoublePrecision`, `StrictDecimal` |
| JSON | `StrictJson(*, none_as_null=False)` |
| Timestamp | `StrictTimestamp(*, timezone=False)` |
| Array | `StrictArray(item_type, *, as_tuple=False, dimensions=None, zero_indexes=False)` |

Las variantes de texto aceptan `length` y `collation`; `StrictVarChar` usa
255 de forma predeterminada y las otras, `None`. Los binarios aceptan
`length=None`. `StrictReal` y `StrictDoublePrecision` tienen la misma
firma que `Float`. `StrictDecimal(precision=10, scale=2, decimal_return_scale=None, *, asdecimal=True)`
exige precisión entera positiva y escala entera entre cero y la precisión,
sin booleanos. Pasa ambos números o ambos `None`.

`StrictArray(Integer())` recibe una declaración de columna, no un tipo
Python. ARRAY y JSON necesitan motores compatibles.
`StrictJson(none_as_null=True)` guarda `None` de Python como `NULL` de
SQL en vez de `null` de JSON. `SchemaType(name=None)`, `NumericCommon()`
y `MatchType()` son descriptores auxiliares públicos, no elecciones
habituales para columnas de negocio. `ColumnType` identifica el vocabulario
del compilador.

## Modificadores comunes

Todos los tipos de columna ofrecen `.primary()`, `.nullable()`,
`.default(value)`, `.defaultRaw(sql)`, `.unique()`, `.index()`,
`.foreign("table.column")`, `.autoIncrement()` y `.comment(text)`.
Modifican y devuelven la misma definición. Los modelos copian las columnas
declaradas en su propia clase al asignarles nombres. Una `TableDefinition`
es inmutable, pero su diccionario y sus definiciones de columna son mutables.
Mantén estables las definiciones compartidas tras compilarlas y crea otra
versión en vez de modificarlas.

`.default(value)` acepta un valor estático o un callable sin argumentos
que se evalúa en inserciones tipadas, no en el constructor del modelo.
`.defaultRaw(sql)` acepta una expresión SQL confiable sin la palabra
`DEFAULT` ni parámetros enlazados. La base de datos la evalúa si se omite
la columna. Por ejemplo, `DateTime().defaultRaw("SYSDATE")` declara un
valor predeterminado de Oracle. Una expresión que no sea una cadena o
esté en blanco lanza `TypeError` o `ValueError`, respectivamente.
Prevalece la última llamada a `default` o `defaultRaw`; `hasDefault()`
reconoce ambas, incluida `.default(None)`.

`.foreign()` acepta exactamente `table.column`; para esquemas o claves compuestas usa las estructuras adecuadas en vez de inventar una cadena con más segmentos.

## Definir claves compuestas y tabla compartida

`TableDefinition(name, columns, primary_key="id", schema=None, comment=None,
composite_primary_key=None, unique_constraints=(), foreign_keys=(), indexes=())`
usa un diccionario vacío si omites `columns`. Las claves del diccionario
dan nombre a las columnas; no tienes que asignarlos por separado. Usa
`columnNames()` para obtener las claves en orden y `hasColumn(name)` para
comprobar si existe una. Importa la definición y las restricciones desde
`orionis.orm.schema`:

```python
from orionis.orm import Integer
from orionis.orm.schema import CompositeForeignKey, TableDefinition, TableIndex

TEAM_MEMBERS_V1 = TableDefinition(
    name="team_members",
    columns={"team_id": Integer(), "member_id": Integer()},
    primary_key="team_id",
    composite_primary_key=("team_id", "member_id"),
    foreign_keys=(
        CompositeForeignKey(("team_id",), "teams", ("id",)),
        CompositeForeignKey(("member_id",), "members", ("id",)),
    ),
    indexes=(TableIndex(("member_id",)),),
)
assert TEAM_MEMBERS_V1.hasColumn("member_id")
```

El ejemplo solo declara la estructura. En una aplicación inicializada,
después de crear `teams` y `members` con sus claves `id`, usa
`await Schema.createFromDefinition(TEAM_MEMBERS_V1)` en una migración
(`Schema` está en `orionis.support.facades`). Un modelo con una sola clave
puede usar la definición versionada como `table_definition`. El
[modelo de usuario](../../../../app/models/user.py) y la
[migración](../../../../database/migrations/m0000000005_create_users_table.py)
de ejemplo comparten así una definición.

`CompositeForeignKey(columns, ref_table, ref_columns, name=None)`
relaciona tuplas ordenadas; `UniqueConstraint(columns, name=None)`
declara unicidad y `TableIndex(columns, name=None, unique=False)`
declara un índice. `ForeignReference(table, column)` representa una
referencia simple.

Una PK compuesta del esquema no añade al Active Record una API completa de identidad compuesta: `find`, `save` y operaciones de instancia siguen usando su `primary_key` singular. Para tablas pivot utiliza relaciones y builders con filtros explícitos por todas las claves. Tampoco una declaración de constraint garantiza enforcement en Redshift; revisa [capacidades del motor](../../../database/docs/es/dialects-and-production.md).
