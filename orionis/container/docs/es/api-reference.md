# Referencia del contenedor

[Índice del manual](README.md) · [English](../en/api-reference.md)

## Importaciones

| Interfaz | Módulo |
| --- | --- |
| `Container` | [`orionis.container.container`](../../container.py) |
| `IContainer` | [`orionis.container.contracts.container`](../../contracts/container.py) |
| `ScopeManager` | [`orionis.container.context.manager`](../../context/manager.py) |
| `ServiceProvider`, `DeferrableProvider` | [`orionis.container.providers`](../../providers/__init__.py) |
| `IServiceProvider` | [`orionis.container.contracts.service_provider`](../../contracts/service_provider.py) |
| `IDeferrableProvider` | [`orionis.container.contracts.deferrable_provider`](../../contracts/deferrable_provider.py) |
| `Facade`, `ScopedFacade` | [`orionis.container.facades.facade`](../../facades/facade.py) |
| `IFacade` | [`orionis.container.contracts`](../../contracts/__init__.py) |
| `Lifetime`, `Binding` | [`orionis.container.enums`](../../enums/__init__.py), [`orionis.container.entities`](../../entities/__init__.py) |
| `CircularDependencyException` | [`orionis.container.exceptions`](../../exceptions/__init__.py) |

Importa `Container` desde el submódulo donde se define. El paquete `facades` también exporta `Facade`. Para `ScopedFacade`, usa `facades.facade`.

## Container

`Container()` implementa `IContainer` y devuelve una instancia por clase concreta de contenedor. Usa `Application` como contenedor de los servicios de una aplicación Orionis.

### Registrar y consultar servicios

```text
instance(abstract: type[Any] | None, instance: object, *, alias: str | None = None, override: bool = False) -> bool
transient(abstract: type[Any] | None, concrete: type[Any], *, alias: str | None = None, override: bool = False) -> bool
singleton(abstract: type[Any] | None, concrete: type[Any], *, alias: str | None = None, override: bool = False) -> bool
scoped(abstract: type[Any] | None, concrete: type[Any], *, alias: str | None = None, override: bool = False) -> bool
bound(key: type[Any] | str) -> bool
```

Los cuatro métodos de registro devuelven `True` al completarse. Pasa `None` en `abstract` para inferir el contrato a partir del objeto o de la clase registrada. `alias` registra una clave textual global opcional y `override=True` permite reemplazar un registro en conflicto. `instance()` publica en el ámbito actual cuando existe y en la caché singleton del contenedor en los demás casos. Los tres métodos de registro de clases guardan la asociación en el contenedor.

`bound()` consulta el ámbito actual y los registros instalados. Una declaración diferida por sí sola no cuenta como registro. Un registro de tipo `scoped` puede existir aunque el llamador necesite entrar en un ámbito para resolverlo.

### Resolver e invocar

```text
async make[T](key: type[T], *args: object, **kwargs: object) -> T
async make(key: str, *args: object, **kwargs: object) -> Any
async build[T](type_: type[T], *args: object, **kwargs: object) -> T
async invoke(fn: Callable[..., Any], *args: object, **kwargs: object) -> Any
async call(instance: object, method_name: str, *args: object, **kwargs: object) -> Any
```

| Método | Resultado |
| --- | --- |
| `make` | Resuelve un tipo o alias a través de los registros instalados o de un proveedor diferido. También puede construir una clase sin registrar. |
| `build` | Construye la clase indicada con inyección de dependencias, con independencia de que exista una implementación registrada o una instancia en caché para esa clase. |
| `invoke` | Inyecta los argumentos omitidos en una función o método compatible, espera el callable si es asíncrono y devuelve su resultado. |
| `call` | Busca un método por nombre en el objeto indicado y lo invoca con las mismas reglas de inyección. |

Los argumentos explícitos se pasan al constructor o callable. Si `make()` encuentra una instancia ya creada, reutiliza esa instancia. Consulta [Registro e invocación](bindings-and-invocation.md) para ver el comportamiento de las anotaciones, los alias y el reemplazo de registros.

## ScopeManager

```text
Container.beginScope() -> ScopeManager
Container.getCurrentScope() -> ScopeManager | None

ScopeManager.isActive: bool
ScopeManager.set(key: object, value: Any) -> None
async ScopeManager.get(key: object) -> Any | None
async ScopeManager.resolve(key: object) -> Any
ScopeManager.clear() -> None
```

Usa `async with container.beginScope() as scope:` para entrar en un gestor nuevo. `getCurrentScope()` devuelve el gestor guardado en el contexto actual. Una tarea hija puede conservarlo después del cierre. La propiedad booleana `scope.isActive` indica si sigue abierto.

El gestor admite además `key in scope`, `scope[key]` y `scope[key] = value`. El acceso con corchetes devuelve el valor guardado sin procesarlo o `None`. `get()` espera una tarea guardada o inicia una corrutina guardada. `resolve()` lanza `KeyError` si `get()` devuelve `None`. Consulta [Ámbitos y concurrencia](scopes-and-concurrency.md) para conocer las reglas de limpieza y concurrencia.

## Hooks de proveedores y fachadas

```text
ServiceProvider(app: IApplication)
ServiceProvider.register() -> None
async ServiceProvider.boot() -> None
DeferrableProvider.provides() -> list[type | str]
```

`register()` es síncrono y `boot()` es asíncrono. Un proveedor diferido también hereda de `DeferrableProvider` e implementa el método de clase `provides()` para declarar sus claves de clase y de alias. `Application` controla el descubrimiento y la activación.

```text
Facade.getFacadeAccessor() -> str | type
async Facade.resolve(*args: object, **kwargs: object) -> object
async Facade.pin() -> None
Facade.unpin() -> None

ScopedFacade.scopedInstance() -> object
async ScopedFacade.resolve(*_args: object, **_kwargs: object) -> object
async ScopedFacade.pin() -> None
ScopedFacade.unpin() -> None
```

Los hooks de fachada son métodos de clase. Implementa `getFacadeAccessor()` en cada fachada concreta. `Facade.pin()` conserva la instancia resuelta para el acceso delegado a miembros hasta llamar a `unpin()`. `Facade.resolve()` sigue llamando al contenedor de la aplicación. `ScopedFacade` lee una entrada ya publicada en un ámbito activo. Su `pin()` valida que esté disponible y su `unpin()` no tiene efecto. Consulta [Proveedores y fachadas](providers-and-facades.md) para ver los modos de acceso y el ciclo de vida.

## Errores y tipos de implementación

| Excepción | Causa habitual |
| --- | --- |
| `TypeError` | Tipo de registro inválido, callable o argumentos incorrectos, o una dependencia que no se puede inyectar en esa llamada. |
| `ValueError` | Alias inválido o duplicado, registro en conflicto sin reemplazo o alias sin resolver en `make()`. |
| `AttributeError` | `call()` no encuentra el método indicado. |
| `RuntimeError` | Resolución de un registro `scoped` sin un ámbito activo, intento de reutilizar un ámbito cerrado o inicialización pendiente de la aplicación o del ámbito que requiere una fachada. |
| `KeyError` | `scope.resolve()` no encuentra un valor utilizable. |
| `CircularDependencyException` | La resolución de dependencias encuentra un ciclo. |
| `NotImplementedError` | Una fachada hereda el accessor base sin definir su clave. |

Los errores de constructores, callables y hooks de proveedores se propagan al llamador. `Lifetime` contiene `TRANSIENT`, `SINGLETON` y `SCOPED`. `Binding` describe una entrada del registro. Usa los métodos de registro para instalar servicios. Los planes de invocación, la variable de contexto del ámbito, los bloqueos de creación y las cachés de proveedores diferidos forman parte de la implementación.
