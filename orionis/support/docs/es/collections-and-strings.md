# Transformar colecciones y cadenas

[Manual](README.md) · [English](../en/collections-and-strings.md)

## Inicio rápido

```python
from orionis.support.types import Collection, Stringable

names = Collection(["Ada", "Grace", "Linus"])
long_names = names.filter(lambda name: len(name) > 3).map(str.upper)

assert long_names.all() == ["GRACE", "LINUS"]
assert Stringable("  Orionis framework  ").squish().slug() == "orionis-framework"
```

## Preparar un resumen sin cambiar los datos originales

`Collection` trabaja en memoria. Usa consultas de Database/ORM para filtrar grandes volúmenes antes de materializarlos; encadenar `where()` sobre una colección no envía SQL. `filter`, `map`, `pluck`, `where`, `chunk`, `forPage` y las operaciones de consulta devuelven otra colección. `push`, `put`, `forget`, `merge` y `transform` modifican la actual. Los elementos anidados pueden seguir siendo los mismos objetos: una colección nueva no significa una copia profunda.

En este programa, el pipeline produce etiquetas para los productos disponibles. `where("stock", ">", 0)` admite un operador explícito; `where("active", True)` usa igualdad. Los tipos no comparables pueden ser omitidos por el filtro. `groupBy(key)` ordena las claves para agrupar: usa valores comparables entre sí. `unique()` con elementos hashables usa un set y no promete orden estable; si el orden importa, elige una transformación cuya estabilidad controles.

`Stringable` es un `str` inmutable: cada transformación produce otro valor. `slug` crea un texto apto para identificadores pero no comprueba su unicidad en la base de datos. `toHtmlString()` aplica `html.escape` y devuelve un `Stringable` ordinario. Un motor de plantillas con autoescape puede escapar de nuevo sus entidades; tenlo en cuenta al elegir dónde escapar el texto. El hashing genérico de texto (`md5`, `sha1`, `sha256`) no sustituye los algoritmos de contraseña del módulo Hashing.

`pull(key)` elimina y devuelve el elemento del índice o clave indicado, o
`None` si no existe. `shift()` no recibe una clave. Sobre una colección de
lista no vacía, `random()` devuelve un elemento y `random(count)` muestrea
sin reemplazo, modifica la colección y la devuelve. Cero la vacía; en una
colección ya vacía ambas llamadas devuelven `None`. `mapInto(Target, **kwargs)`
pasa argumentos por nombre junto con cada elemento. Las operaciones que
aceptan `ICollection` también admiten otras implementaciones del contrato.

`sum`, `avg`, `min` y `max` leen claves literales de diccionarios, incluidas
`"items"`, `"values"`, `""` y `"a.b"`. En objetos leen atributos. Omiten los
campos ausentes y conservan el cero y el valor explícito `None`. Este último
puede hacer que el cálculo numérico devuelva cero. Usa `pluck("a.b")` para
recorrer una ruta anidada.

`whereIn` admite coincidencias por igualdad o por representación textual.
Por ejemplo, el candidato `1` coincide con `1` y `"1"`. Un campo ausente se
compara como `None`. `whereNotIn` devuelve el complemento en el orden original.
Ambos filtros indexan los candidatos hashables. Si hay muchos valores no
hashables, la búsqueda por fila aún puede ser lineal.

El texto de reemplazo de `replace()` es literal incluso en búsquedas que ignoran mayúsculas. `replaceArray()` consume en orden las coincidencias del texto original, sin volver a buscar en los valores insertados. `replaceMatches()` conserva la API de expresiones regulares. `stripTags(allowed_tags)` conserva las etiquetas permitidas con sus atributos, elimina las demás etiquetas y conserva su texto; una lista no vacía también decodifica entidades HTML. Esta operación no sanitiza HTML. `encrypt()` y `decrypt()` delegan en el servicio Crypt configurado y devuelven cadenas ordinarias.

`toDate(format_str="%Y-%m-%d")` devuelve un `datetime` de la biblioteca
estándar. Omitir el argumento usa `strptime` con ese formato de solo fecha;
**pasa `None` explícitamente** para analizar una marca temporal ISO. Se
conserva el desplazamiento explícito; sin él se usa la zona de la aplicación.
`Stringable.toDate` no tiene parámetro `tz`. Un texto inválido lanza `ValueError`.
Si el formato indica el día del mes y omite el año, se usa 1900. Para
interpretar el 29 de febrero, incluye un año bisiesto en el texto y en el formato.

`Stringable.split()` y `split(None, limit)` usan la separación nativa por espacios, incluida la entrada vacía y los espacios consecutivos. Un patrón textual mantiene la separación regex; un entero positivo conserva los fragmentos de longitud fija. El modo de fragmentos conserva todos los elementos independientemente de `limit`. Los tamaños inválidos y límites no enteros lanzan errores explícitos en vez de descartar la entrada silenciosamente.

## Paginación y serialización

`Collection(items=None)` conserva la lista o diccionario suministrado.
`all()` devuelve ese mismo objeto, no una copia. `groupBy(key).all()` devuelve
un diccionario de claves a listas (`{}` si no hay grupos). Iterar la colección
agrupada recorre sus claves, así que `serialize()` no exporta ese diccionario.
Sobre una lista usa `serialize()` o `to_dict()` de cada elemento si existe;
si no, devuelve el elemento sin transformar. `toJson(**kwargs)` codifica la
lista mediante `json.dumps`; un objeto arbitrario requiere un codificador compatible.

En colecciones agrupadas o con un diccionario como base, `first()`, `last()`
e `implode()` usan las claves en orden de iteración. Usa `get(key)` para
obtener un grupo. Los cortes, `take`, `forPage` y las partes de `chunk`
conservan cada clave con su valor.

```python
from orionis.support.types import Collection

rows = Collection([{"g": "beta", "items": 4}, {"g": "alpha", "items": 2}])
assert rows.sum("items") == 6
groups = rows.groupBy("g")
assert groups.first() == "alpha"
assert groups.forPage(2, 1).all() == {"beta": [{"g": "beta", "items": 4}]}
```

Mantén la colección y sus elementos sin cambios mientras la uses como clave
de diccionario o miembro de un conjunto. Los elementos de una lista deben
ser hashables. En diccionarios el hash depende de las claves sin importar su
orden. La igualdad también compara los valores, que pueden ser listas u otros
datos no hashables.

`unique(key=None)` tiene dos comportamientos de orden en listas. Sin clave,
con elementos hashables, no dependas del orden. Con un campo o selector
conserva el primer representante de cada valor. Las estructuras integradas
no hashables pueden indexarse en entradas grandes; los casos pequeños
(hasta 128) y valores no admitidos o cíclicos recurren a comparaciones
por igualdad. Prefiere una clave de negocio hashable a presuponer una
complejidad común a todos los tipos.

```python
from orionis.support.types import Collection, Stringable

rows = Collection([{"id": 2, "tag": "a"}, {"id": 1, "tag": "b"}, {"id": 2, "tag": "c"}])
assert rows.unique("id").pluck("tag").all() == ["a", "b"]
assert len(rows.groupBy("id").all()[2]) == 2
assert (
    Stringable("2026-01-15T08:30:00+02:00").toDate(None).utcoffset().total_seconds()
    == 7200
)
```

`forPage(page, number)` selecciona una ventana de una colección ya cargada y no conoce el total persistido en una base de datos. `chunk(size)` agrupa elementos en memoria. `chunk` requiere un tamaño positivo y `forPage` un `number` positivo; las páginas inferiores a 1 se normalizan a 1. Usa `serialize()` para estructuras serializables y `toJson(**kwargs)` para JSON; el resultado de `all()` puede exponer la estructura actual. Evita compartir y mutar la misma instancia entre tareas.

```python
from orionis.support.types import Collection, Stringable

products = Collection(
    [
        {"name": "Desk lamp", "stock": 3, "active": True},
        {"name": "Notebook", "stock": 0, "active": True},
        {"name": "USB cable", "stock": 2, "active": False},
    ]
)
labels = products.where("active", True).where("stock", ">", 0).pluck("name")
slugs = labels.map(lambda name: str(Stringable(name).slug()))
assert slugs.all() == ["desk-lamp"]
assert products.count() == 3
assert Stringable("  Ada   Lovelace  ").squish().value() == "Ada Lovelace"
```

## Fuentes y siguientes pasos

[collection.py](../../types/collection.py) · [stringable.py](../../types/stringable.py)

[Volver al índice del módulo](README.md).
