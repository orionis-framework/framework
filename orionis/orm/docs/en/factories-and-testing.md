# Factories and testing

[ORM index](README.md) | [API reference](api-reference.md) | [Español](../es/factories-and-testing.md)

A factory builds example models through their normal constructor. Use factories for tests and development data; they do not discover relationships, migrate tables, or automatically hash passwords.

## Generate reproducible data without persistence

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

Set `model` to a concrete subclass of `Model` and implement synchronous
`definition() -> dict` with string keys. `Factory(*, locale=None, seed=None)`
takes a nonempty explicit locale string and an optional integer seed (not a
boolean). Each instance has its own random generator. `count(n)` takes a
nonnegative integer, defaulting to one. `make(**overrides)` does not
access the database or fire persistence events: count one returns a model;
all other counts return a `Collection`, empty for `count(0)`.

## States, sequences, and overrides

`state({...})` adds fixed attributes; `state(callback)` takes a synchronous
callable receiving a detached copy of the current attributes and returning
a dictionary. Precedence is `definition()` → states in registration order
→ sequence → keyword overrides passed to the terminal. The merged result
goes through the model constructor, so columns and mass-assignment rules
still apply. Nested attributes are copied between generated models.

`Sequence(*entries)` needs at least one dictionary or synchronous callback.
A callback receives the absolute zero-based index and returns a dictionary.
Entries cycle; the index belongs to the factory, advances across calls and
resets when `factory.sequence(sequence)` is called.

`self.fake` wraps Faker with camelCase names such as `firstName()`, `safeEmail()`, and `word()`. `locale=` selects a locale; otherwise the factory attempts `app.locale` and falls back to `en_US` when configuration or a usable locale is unavailable. `fake.unique` remembers values seen by that instance; `clearUnique()` resets that registry. A derived unique view initially shares the seen-value history; clearing that view starts an independent history, matching Faker's behavior. Faker uniqueness does not ensure uniqueness against existing database rows. Do not use generated data for real credentials.

Localized formatters depend on the selected locale. Use `en_IN` for
`standardLicensePlate()`, `es_AR` for `companyCuit()` and `es_VE` for
`cedula()` or `rif()`. The same methods are available through `unique`
and `optional` when the locale provides them.

Faker's temporal methods with a `tzinfo` parameter default to the application timezone. Pass another timezone or use `tzinfo=None` for the provider's native behavior.

`fake.optional` exposes a provider view accepting `prob` and may return
`None`; `fake.addProvider(provider)` registers custom providers and
invalidates cached methods. `seedInstance(seed=None)` and
`seedLocale(locale, seed=None)` provide explicit reseeding; `locales`
returns a detached list. `UniqueFake` and `OptionalFake` are the public
types of these views. See the [typed Faker facade](../../factories/fake.pyi)
for provider and extension signatures.

## Persist with controlled failures

With the application booted and `products` migrated on the default connection:

```python
from orionis.support.facades import DB


async def create_catalog():
    async with DB.transaction():
        return await ProductFactory(seed=7).count(3).create(status="published")
```

`create(**overrides)` constructs each model with its normal mutators and
casts, awaits its `save()` with the normal event lifecycle, and returns the
same cardinality as `make()`. **It opens no transaction itself**: earlier
writes can survive a later failure. Use a transaction on the model's
connection and let errors propagate out of it when the batch must succeed
or roll back as one unit. A veto raises `FactoryPersistenceException`,
unlike `Model.create()`, which returns the instance.

## Generate incrementally

`iterMake(**overrides)` yields unsaved models without a complete result
collection; `iterCreate(**overrides)` is an async iterator that saves one
at a time. Close partially consumed iterators before reusing the factory.
Use `contextlib.aclosing` when stopping async iteration early:

```python
from contextlib import aclosing


async def create_first_product():
    factory = ProductFactory(seed=7).count(100)
    async with aclosing(factory.iterCreate()) as stream:
        async for product in stream:
            return product
```

This example persists only the first model and requires database infrastructure. It is not ORM query streaming.

A factory retains count, states, sequence position and Faker state.
Use one instance per task. The factory exceptions are available from
`orionis.orm.factories` and extend `FactoryException`:

| Exception | Meaning |
| --- | --- |
| `FactoryConfigurationException` | Invalid model, count, locale, seed, state or sequence configuration. |
| `FactoryDefinitionException` | Missing or non-synchronous definition, or invalid attributes returned by a definition, state or sequence. |
| `FactoryPersistenceException` | A model did not save, such as when an event vetoes persistence. |
| `FactoryConcurrencyException` | Overlapping use of the same factory or reconfiguration while iteration is active. |
| `FactoryDependencyException` | Legacy export; the normal factory generation and save paths do not raise it. |

Mass-assignment and SQL errors retain their ORM or Database exception types.
If a factory requires constructor dependencies, build it through the booted
application (`await app.build(ProductFactory, seed=7)`), or pass them
explicitly to its constructor.

For persistence tests, use a dedicated SQLite `:memory:` manager or a
temporary database. `ConnectionResolver.setManager(manager)` installs the
process-wide bridge; restore the previous manager or call `clear()` in a
standalone test, and disconnect the test-owned manager at teardown. Do not
replace the global resolver while other tasks use it. Run the public ORM
suite in the core checkout with `uv run orionis tests --start-dir=tests/orm`.
Other backend tests need their own fixtures. See [Testing](../../../test/docs/en/README.md).
