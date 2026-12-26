# Factories y pruebas

[Índice del ORM](README.md) | [Referencia de API](api-reference.md) | [English](../en/factories-and-testing.md)

Una factory construye modelos de ejemplo mediante su constructor normal. Úsala para tests y datos de desarrollo; las factories no descubren relaciones, migran tablas ni convierten automáticamente contraseñas en hashes.

## Generar datos reproducibles sin persistir

```python
from typing import ClassVar
from orionis.orm import Integer, Model, String
from orionis.orm.factories import Factory, Sequence


class Product(Model):
    id = Integer().primary().autoIncrement()
    name = String(120)
    status = String(30)
    timestamps = False
    fillable: ClassVar[list[str]] = ["name", "status"]


class ProductFactory(Factory[Product]):
    model = Product

    def definition(self) -> dict:
        return {"name": self.fake.word(), "status": "draft"}


products = (
    ProductFactory(seed=7)
    .count(2)
    .sequence(Sequence({"status": "draft"}, {"status": "published"}))
    .make()
)
assert [product.status for product in products] == ["draft", "published"]
assert all(product.isDirty("name") for product in products)
```

Asigna a `model` una subclase concreta de `Model` e implementa
`definition() -> dict` de forma síncrona, con claves de tipo cadena.
`Factory(*, locale=None, seed=None)` acepta un locale explícito no vacío
y una semilla entera opcional (no booleana). Cada instancia tiene su
propio generador aleatorio. `count(n)` admite un entero no negativo y
el valor inicial es uno. `make(**overrides)` no accede a la base ni
dispara eventos de persistencia: con uno devuelve un modelo; con
cualquier otra cantidad devuelve una `Collection`, vacía con `count(0)`.

## Estados, secuencias y overrides

`state({...})` añade atributos fijos; `state(callback)` recibe un
callable síncrono que toma una copia independiente de los atributos
actuales y devuelve un diccionario. El orden de precedencia es
`definition()` → estados en orden de registro → secuencia → argumentos
con nombre del terminal. El resultado combinado pasa por el constructor
del modelo, con sus columnas y reglas de asignación masiva. Los atributos
anidados se copian entre modelos generados.

`Sequence(*entries)` necesita al menos un diccionario o callback síncrono.
El callback recibe el índice absoluto desde cero y devuelve un diccionario.
Las entradas se repiten en ciclo; el índice pertenece a la factory,
avanza entre llamadas y se reinicia al llamar `factory.sequence(sequence)`.

`self.fake` es la facade de Faker con nombres camelCase: `firstName()`, `safeEmail()` y `word()` son ejemplos. `locale=` selecciona idioma; sin él se intenta `app.locale` y se utiliza `en_US` si no hay configuración/locale usable. `fake.unique` conserva valores vistos por esa instancia; `clearUnique()` permite reiniciar ese registro. Una vista unique derivada comparte inicialmente el historial de valores; limpiar esa vista inicia un historial independiente, conforme al comportamiento de Faker. La unicidad de Faker no garantiza unicidad contra filas existentes en la base. No uses estos datos para credenciales reales.

Los generadores locales dependen de la configuración regional. Usa `en_IN`
para `standardLicensePlate()`, `es_AR` para `companyCuit()` y `es_VE` para
`cedula()` o `rif()`. Las vistas `unique` y `optional` también exponen
los métodos disponibles en la región elegida.

Los generadores temporales de Faker que aceptan `tzinfo` usan la zona de la aplicación por defecto. Puedes indicar otra zona o pasar `tzinfo=None` para usar el comportamiento original del proveedor.

`fake.optional` ofrece una vista cuyos métodos aceptan `prob` y pueden
devolver `None`; `fake.addProvider(provider)` registra proveedores
personalizados e invalida los métodos en caché. `seedInstance(seed=None)`
y `seedLocale(locale, seed=None)` permiten volver a inicializar el
generador; `locales` devuelve una lista independiente. `UniqueFake` y
`OptionalFake` son los tipos públicos de esas vistas. Consulta las firmas
de proveedores y extensiones en la [facade tipada de Faker](../../factories/fake.pyi).

## Persistir con control de fallos

Con la aplicación inicializada y `products` migrada en la conexión predeterminada:

```python
from orionis.support.facades import DB


async def create_catalog():
    async with DB.transaction():
        return await ProductFactory(seed=7).count(3).create(status="published")
```

`create(**overrides)` construye cada modelo con sus mutadores y casts,
espera su `save()` con el ciclo de eventos habitual y devuelve la misma
cardinalidad que `make()`. **No abre su propia transacción**: las escrituras
anteriores pueden persistir si otra falla. Usa una transacción en la
conexión del modelo y deja que el error salga de ella si necesitas
confirmar o revertir todo el lote. Un veto lanza
`FactoryPersistenceException`, a diferencia de `Model.create()`, que
devuelve la instancia.

## Generar por iteración

`iterMake(**overrides)` produce modelos aún no guardados sin construir
la colección completa; `iterCreate(**overrides)` es un iterador async
que guarda uno a uno. Cierra un iterador parcialmente consumido antes de
reutilizar la factory. Usa `contextlib.aclosing` al interrumpir un
iterador async:

```python
from contextlib import aclosing


async def create_first_product():
    factory = ProductFactory(seed=7).count(100)
    async with aclosing(factory.iterCreate()) as stream:
        async for product in stream:
            return product
```

Este ejemplo persiste solo el primero y necesita infraestructura de base. No es una API de lectura streaming del ORM.

Una factory conserva cantidad, estados, posición en la secuencia y estado
de Faker. Usa una instancia por tarea. Las excepciones de
`orionis.orm.factories` heredan de `FactoryException`:

| Excepción | Significado |
| --- | --- |
| `FactoryConfigurationException` | Modelo, cantidad, locale, semilla, estado o secuencia no válidos. |
| `FactoryDefinitionException` | Definición ausente o no síncrona, o atributos inválidos devueltos por la definición, un estado o una secuencia. |
| `FactoryPersistenceException` | Un modelo no se guardó, por ejemplo ante un veto de evento. |
| `FactoryConcurrencyException` | Uso solapado de una factory o reconfiguración durante la iteración. |
| `FactoryDependencyException` | Exportación de compatibilidad; los flujos normales de generación y guardado no la lanzan. |

Los errores de asignación masiva y SQL conservan los tipos de ORM o
Database. Si la factory requiere dependencias en su constructor,
constrúyela mediante la aplicación inicializada
(`await app.build(ProductFactory, seed=7)`) o pásalas explícitamente.

Para pruebas de persistencia, usa un gestor SQLite `:memory:` exclusivo
o una base temporal. `ConnectionResolver.setManager(manager)` instala el
puente de todo el proceso; restaura el gestor anterior o llama `clear()`
en una prueba independiente y desconecta el gestor de pruebas al terminar.
No sustituyas el resolver global mientras otras tareas lo usen. Ejecuta
la suite pública del ORM en el checkout del framework con
`uv run orionis tests --start-dir=tests/orm`. Los demás motores
requieren fixtures propios. Consulta [Testing](../../../test/docs/es/README.md).
