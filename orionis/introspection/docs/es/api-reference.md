# Referencia de la API de introspección

[Índice del módulo](README.md) · [English](../en/api-reference.md)

## Importaciones públicas

| Tipo | Importar desde |
| --- | --- |
| `Reflection`, `ReflectionAbstract`, `ReflectionConcrete`, `ReflectionInstance`, `ReflectionCallable`, `ReflectionModule`, `ReflectDependencies`, `ModuleInspector` | [`orionis.introspection`](../../__init__.py) |
| `Argument` | [`orionis.introspection.dependencies.entities.argument`](../../dependencies/entities/argument.py) |
| `Signature` | [`orionis.introspection.dependencies.entities.signature`](../../dependencies/entities/signature.py) |

Los ocho nombres de la primera fila están disponibles en la raíz del paquete. Para anotar tipos de resultados, importa las entidades desde los módulos donde se definen.

## Factorías y objetos admitidos

`Reflection` ofrece factorías estáticas que devuelven objetos especializados con los contratos indicados. Los predicados de esta lista aplican las clasificaciones de Orionis o determinan si una clase es abstracta. La [implementación de Reflection](../../reflection.py) también enumera los predicados de estilo `inspect` para tipos, callables, generadores, corrutinas, descriptores, código, marcos de ejecución y trazas. Consulta [los flujos de reflexión](reflection.md).

```text
instance(instance: T) -> IReflectionInstance[T]
abstract(abstract: type) -> IReflectionAbstract
concrete(concrete: type) -> IReflectionConcrete
module(module: str) -> IReflectionModule
callable(fn: Callable) -> IReflectionCallable
isAbstract(obj: object) -> bool
isConcreteClass(obj: object) -> bool
isInstance(obj: object) -> bool
isGeneric(obj: object) -> bool
isProtocol(obj: object) -> bool
isTypingConstruct(obj: object) -> bool
```

## Funciones y otros callables

```text
ReflectionCallable(fn: Callable)
getCallable() -> Callable
getName() -> str
getModuleName() -> str
getModuleWithCallableName() -> str
getDocstring() -> str
getSourceCode() -> str
getFile() -> str
getSignature() -> inspect.Signature
getDependencies() -> Signature
clearCache() -> None
```

Usa `getSignature()` para la firma de llamada de Python y `getDependencies()` para los metadatos de Orionis. `getDocstring()` devuelve una cadena vacía si el callable carece de docstring. La inspección del código puede fallar si la fuente no está disponible. Consulta [ReflectionCallable](../../callables/reflection.py).

## Clases concretas

```text
ReflectionConcrete(concrete: type)
getClass() -> type
getClassName() -> str
getModuleName() -> str
getModuleWithClassName() -> str
getDocstring() -> str | None
getBaseClasses() -> list[type]
getSourceCode(method: str | None = None) -> str | None
getFile() -> str
getAnnotations() -> dict[str, object]
getAttribute(name: str, default: Any = None) -> Any
setAttribute(name: str, value: object) -> bool
removeAttribute(name: str) -> bool
getAttributes() -> dict
getMethods() -> list[str]
getPublicSyncMethods() -> list[str]
getPublicAsyncMethods() -> list[str]
getPublicClassMethods() -> list[str]
getPublicStaticMethods() -> list[str]
getProperty(name: str) -> Any
getPropertySignature(name: str) -> inspect.Signature
getPropertyDocstring(name: str) -> str | None
getConstructorSignature() -> inspect.Signature
getMethodSignature(name: str) -> inspect.Signature
setMethod(name: str, method: Callable) -> bool
removeMethod(name: str) -> bool
constructorSignature() -> Signature
methodSignature(method_name: str) -> Signature
clearCache() -> None
```

Los selectores de miembros de esta lista admiten variantes para nombres protegidos y privados. Las listas de métodos también distinguen métodos de clase, estáticos, síncronos y asíncronos. Usa `getMethodSignature()` o `getConstructorSignature()` para obtener una `inspect.Signature`, y `methodSignature()` o `constructorSignature()` para los metadatos de dependencias. Consulta [ReflectionConcrete](../../concretes/reflection.py).

## Clases abstractas

```text
ReflectionAbstract(abstract: type)
getClass() -> type
getClassName() -> str
getBaseClasses() -> list[type]
getSourceCode() -> str
getFile() -> str
getAttribute(attribute: str) -> object | None
setAttribute(name: str, value: object) -> bool
removeAttribute(name: str) -> bool
getMethods() -> list[str]
getProperties() -> list[str]
getPropertySignature(name: str) -> inspect.Signature
getPropertyDocstring(name: str) -> str | None
getMethodSignature(name: str) -> inspect.Signature
removeMethod(name: str) -> bool
constructorSignature() -> Signature
methodSignature(method_name: str) -> Signature
clearCache() -> None
```

Usa este reflector con clases que aún tienen miembros abstractos. Modificar atributos o eliminar métodos puede cambiar el carácter abstracto de la clase. Consulta [ReflectionAbstract](../../abstract/reflection.py).

## Instancias

```text
ReflectionInstance(instance: T)
getInstance() -> T
getClass() -> type[T]
getBaseClasses() -> tuple[type, ...]
getSourceCode(method: str | None = None) -> str | None
getFile() -> str | None
getAttribute(name: str, default: Any = None) -> Any
getAttributeDocstring(name: str) -> str | None
setAttribute(name: str, value: Any) -> bool
removeAttribute(name: str) -> bool
getMethods() -> list[str]
getMethodSignature(name: str) -> inspect.Signature
getMethodDocstring(name: str) -> str | None
setMethod(name: str, method: Callable) -> bool
removeMethod(name: str) -> None
getProperty(name: str) -> Any
getPropertySignature(name: str) -> inspect.Signature
getPropertyDocstring(name: str) -> str
constructorSignature() -> Signature
methodSignature(method_name: str) -> Signature
clearCache() -> None
```

El reflector requiere una instancia admitida de una clase definida en un módulo importable. Si la instancia carece de una redefinición propia, `removeMethod()` puede borrar la definición de la clase y afectar a otras instancias. Consulta [ReflectionInstance](../../instances/reflection.py).

## Firmas de dependencias

```text
ReflectDependencies(target: object | None = None)
constructorSignature() -> Signature
methodSignature(method_name: str) -> Signature
callableSignature() -> Signature
```

`ReflectDependencies` inspecciona el objeto recibido al construirse. `constructorSignature()` lee `__init__`. Un método inexistente produce `AttributeError`, un objeto que no es callable produce `TypeError` y una firma inaccesible puede producir `ValueError`. Consulta [ReflectDependencies](../../dependencies/reflection.py) y [los flujos de dependencias](dependencies-and-discovery.md).

### Entidades de firma y argumento

`Signature` agrupa por nombre los valores `Argument` en `resolved`, `unresolved` y `ordered`. La dataclass congelada protege la asignación de sus campos. Trata sus diccionarios como datos de solo lectura porque otras llamadas pueden reutilizar los resultados en caché.

```text
hasParameters() -> bool
noArgumentsRequired() -> bool
hasUnresolvedArguments() -> bool
getResolved() -> dict[str, Argument]
getUnresolved() -> dict[str, Argument]
getAllOrdered() -> dict[str, Argument]
getPositionalOnly() -> dict[str, Argument]
getKeywordOnly() -> dict[str, Argument]
toDict() -> dict[str, Argument]
resolvedToDict() -> dict[str, Argument]
unresolvedToDict() -> dict[str, Argument]
arguments() -> ItemsView[str, Argument]
```

`Argument` expone `name`, `resolved`, `module_name`, `class_name`, `type`, `full_class_path`, `is_keyword_only` (por defecto `False`), `is_schema` (por defecto `False`) y `default` (por defecto `None`). Una referencia futura marcada como resuelta puede seguir careciendo de un tipo inyectable en tiempo de ejecución. `getPositionalOnly()` incluye todos los parámetros registrados que no son exclusivos por nombre. Conserva `inspect.Signature` para distinguir los parámetros delimitados por `/`. Consulta [Argument](../../dependencies/entities/argument.py) y [Signature](../../dependencies/entities/signature.py).

## Módulos importados

```text
ReflectionModule(module: str)
getModule() -> object
hasClass(class_name: str) -> bool
getClass(class_name: str) -> type | None
setClass(class_name: str, cls: type) -> bool
removeClass(class_name: str) -> bool
getClasses() -> dict
getConstant(constant_name: str) -> object | None
getConstants() -> dict
getFunctions() -> dict
getPublicSyncFunctions() -> dict
getPublicAsyncFunctions() -> dict
getImports() -> dict
getFile() -> str
getSourceCode() -> str
clearCache() -> None
```

Los diccionarios de miembros describen el espacio de nombres importado y pueden incluir clases o funciones importadas. Los selectores de visibilidad se aplican a clases, constantes y funciones. Las funciones también se clasifican como síncronas o asíncronas. `getImports()` enumera los atributos cuyo valor es un módulo. Consulta [ReflectionModule](../../modules/reflection.py).

Los cinco reflectores admiten `reflector[key]`, asignación, pertenencia y eliminación en su caché en memoria. Usa `clearCache()` tras cambiar el objeto reflejado desde fuera del reflector. Consulta [el comportamiento de la caché](reflection.md).

## Descubrimiento y carga de clases

```text
discoverModules(base_path: Path, target_path: Path) -> set[str]
loadClass(module_path: str | None = None, class_name: str | None = None, *, metadata: dict[str, str] | None = None) -> type
fileImportsAny(file_path: Path, target_modules: set[str], *, allow_empty: bool = False) -> bool
discoverFrozenDataclasses(modules: set[str]) -> set[tuple[str, str, str, type[Any]]]
```

`loadClass()` acepta nombres explícitos de módulo y clase o metadatos con `module` y `class` cuando se omiten ambos argumentos explícitos. Las importaciones fallidas y los metadatos inválidos producen errores. `discoverModules()` enumera nombres y `fileImportsAny()` analiza código fuente. `loadClass()` y `discoverFrozenDataclasses()` importan código Python. Consulta [ModuleInspector](../../modules/inspector.py) y [los flujos de descubrimiento](dependencies-and-discovery.md).
