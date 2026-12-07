# Proveedores de servicios y fachadas

Un proveedor declara vinculaciones e inicializa servicios de `Application`.
Una fachada expone un servicio a través de una clase. Usa inyección cuando la
dependencia forme parte de la firma del consumidor. Usa una fachada cuando la
API consumidora necesite acceso desde la clase. Consulta las importaciones y
firmas en la [referencia de la API](api-reference.md).

## Registrar e iniciar proveedores

Importa `ServiceProvider` desde `orionis.container.providers`. Su constructor
guarda la aplicación en `self.app`. Sobrescribe `register()` como método
síncrono para declarar vinculaciones. Sobrescribe `async def boot()` para
inicializar un servicio o resolver otro con `await self.app.make(...)`. Los
métodos base no realizan ninguna acción. Conserva el constructor heredado y
consulta el contenedor de forma explícita para resolver las dependencias de
cada método. Application invoca ambos métodos sin argumentos.

Pasa las clases a `app.withProviders(...)` antes de `app.create()` o
`await app.boot()`. Decláralas en el nivel superior del módulo para que
Application pueda cargarlas por el nombre del módulo y de la clase. La
aplicación también descubre subclases concretas de `ServiceProvider` definidas
en módulos de la ruta configurada como `app_providers`, que por defecto es
`app/providers`. El descubrimiento omite las clases importadas de otros módulos.

`app.create()` aplica la configuración, registra los proveedores de carga
inmediata y deja en cola sus métodos asíncronos de inicio. `app.isBooted` pasa
a ser verdadero tras la creación y `app.areProvidersBooted` se activa cuando
terminan esos métodos. Los entornos HTTP y CLI ejecutan los métodos pendientes.
Usa `await app.boot()` para código sin servidor HTTP ni kernel de consola que
necesite los proveedores inicializados. Los inicios concurrentes comparten los
mismos métodos. Si uno falla o se cancela, queda pendiente para un reintento.
Procura que `boot()` se pueda reintentar y deja que el entorno de ejecución
dirija el arranque. Ejecutar `await self.app.boot()` dentro de un método de
inicio puede esperar a un arranque que depende del propio método.
[Documentación de Application](../../../foundation/docs/es/README.md)

## Diferir un proveedor hasta la primera resolución

Hereda de `ServiceProvider` y `DeferrableProvider` e implementa `provides()`
como método de clase. Application lo llama al construir el registro de
proveedores. Declara cada contrato y alias que deba activar el proveedor en
la primera resolución y vincúlalos en `register()`. Un alias omitido en
`provides()` queda disponible cuando `register()` lo crea. `bound()` consulta
las vinculaciones actuales. Resolver con `make()` una clave declarada puede
activar el proveedor.

La primera resolución importa el módulo del proveedor si hace falta, registra
sus vinculaciones y ejecuta su método `boot()`. La primera solicitud de
cualquiera de sus claves activa el proveedor completo. Las resoluciones
concurrentes de los servicios declarados comparten el arranque, y el propio
método de inicio puede resolver los servicios ya registrados sin reiniciar el
proveedor. Si `boot()` falla o se cancela después de un registro correcto, una
resolución posterior puede reintentar `boot()` con la misma instancia del
proveedor. Evita ciclos entre las dependencias de inicio y asigna un solo
proveedor a cada contrato y alias. Una declaración posterior de la misma clave
diferida sustituye la entrada anterior. Una vinculación existente puede
satisfacer la solicitud antes de que se ejecute el proveedor diferido. Consulta
las reglas para sustituir registros explícitos en
[vinculaciones](bindings-and-invocation.md).

## Acceder a un servicio a través de una fachada

Hereda de `Facade` desde `orionis.container.facades` e implementa
`getFacadeAccessor()` como método de clase que devuelva un contrato o un alias.
`await MyFacade.resolve()` solicita a la aplicación creada que resuelva esa
clave cada vez, incluso si la fachada está fijada. Espera al arranque completo
si el servicio depende de algún método de inicio de carga inmediata.

Sin una instancia fijada, `await MyFacade.method(...)` resuelve el servicio
en cada llamada, pasa los argumentos al método y espera el resultado si es
awaitable. Usa `await MyFacade.value()` para leer un atributo, o
`async with MyFacade.open(...)` cuando `open()` devuelva directamente un gestor
de contexto asíncrono, como una función decorada con `@asynccontextmanager`.
Los despachadores generados comparten una caché de hasta 1024 pares de clase de
fachada y atributo. Un método especial de Python ausente como `__wrapped__`
produce `AttributeError`.

`await MyFacade.pin()` conserva la instancia resuelta en la clase de la
fachada. Una vez fijada, la fachada reenvía los atributos y métodos de forma
directa. Los métodos síncronos devuelven su valor de inmediato, los asíncronos
siguen requiriendo `await` y los atributos se leen como `MyFacade.value`.
Usa `pin()` para servicios de alcance de proceso, como los singleton. Si fijas
un servicio transitorio, conservas una sola instancia. Fijar un servicio de
ámbito local permite que su instancia sobreviva a ese ámbito.
`MyFacade.unpin()` libera la instancia retenida y restaura el despacho diferido.

### Ejemplo con un singleton diferido

Guarda el proveedor en `app/providers/catalog_provider.py`. Tanto el contrato
como el alias pueden activarlo. La fachada utiliza el alias.

```python
from abc import ABC, abstractmethod

from orionis.container.facades import Facade
from orionis.container.providers import DeferrableProvider, ServiceProvider


class ICatalog(ABC):
    @abstractmethod
    def names(self) -> list[str]:
        raise NotImplementedError


class MemoryCatalog(ICatalog):
    def names(self) -> list[str]:
        return ["book", "lamp"]


class CatalogFacade(Facade):
    @classmethod
    def getFacadeAccessor(cls) -> str:
        return "catalog"


class CatalogProvider(ServiceProvider, DeferrableProvider):
    @classmethod
    def provides(cls) -> list[type | str]:
        return [ICatalog, "catalog"]

    def register(self) -> None:
        self.app.singleton(ICatalog, MemoryCatalog, alias="catalog")
```

Ejecuta este ejemplo desde la raíz del proyecto consumidor después de añadir
el módulo del proveedor. Si el proyecto ya tiene un bootstrap, usa la
aplicación configurada allí. Un proveedor de carga inmediata puede fijar su
singleton durante `boot()` asíncrono cuando los consumidores necesiten acceso
síncrono directo mediante la fachada.

```python
import asyncio
from pathlib import Path

from app.providers.catalog_provider import CatalogFacade, CatalogProvider, ICatalog
from orionis import Application


async def main() -> None:
    app = Application(base_path=Path.cwd()).withProviders(CatalogProvider)
    await app.boot()
    try:
        assert await CatalogFacade.names() == ["book", "lamp"]
        assert await CatalogFacade.resolve() is await app.make(ICatalog)
        await CatalogFacade.pin()
        assert CatalogFacade.names() == ["book", "lamp"]
    finally:
        CatalogFacade.unpin()
        await app.aclose()


asyncio.run(main())
```

## Acceder a un ámbito activo a través de una fachada

Importa `ScopedFacade` desde `orionis.container.facades.facade`. Su clave debe
coincidir con la de una instancia ya materializada en el ámbito activo. Vincula
una instancia lista dentro del ámbito o resuelve una vinculación `scoped` por
contrato para poblar el ámbito antes de usar la fachada. `scopedInstance()` y
los atributos reenviados producen `RuntimeError` cuando no existe un ámbito
activo o falta la entrada. Cuando la tarea propietaria sale del ámbito, este
deja de estar activo para las tareas hijas que lo heredaron.
`await ScopedFacadeSubclass.resolve()` devuelve la misma instancia. `pin()`
solo comprueba su presencia y `unpin()` deja la instancia a cargo del ámbito.
[Ámbitos y concurrencia](scopes-and-concurrency.md)

```python
import asyncio

from orionis.container.container import Container
from orionis.container.facades.facade import ScopedFacade


class LocalContainer(Container):
    pass


class RequestLabel:
    def __init__(self, value: str) -> None:
        self.value = value


class LabelFacade(ScopedFacade):
    @classmethod
    def getFacadeAccessor(cls) -> type[RequestLabel]:
        return RequestLabel


async def main() -> None:
    container = LocalContainer()
    async with container.beginScope():
        label = RequestLabel("request-123")
        container.instance(RequestLabel, label)
        assert LabelFacade.scopedInstance() is label
        assert LabelFacade.value == "request-123"


asyncio.run(main())
```

En el framework, consulta la [fachada `Session`](../../../support/facades/session.py)
de ámbito de solicitud y su [registro en el ámbito](../../../session/manager.py).
También puedes consultar la [implementación de proveedores](../../providers/service_provider.py),
la [implementación de fachadas](../../facades/facade.py) y
[Application](../../../foundation/application.py).

[Índice del módulo](README.md)
