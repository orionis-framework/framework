# Introspection API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Public imports

| Type | Import from |
| --- | --- |
| `Reflection`, `ReflectionAbstract`, `ReflectionConcrete`, `ReflectionInstance`, `ReflectionCallable`, `ReflectionModule`, `ReflectDependencies`, `ModuleInspector` | [`orionis.introspection`](../../__init__.py) |
| `Argument` | [`orionis.introspection.dependencies.entities.argument`](../../dependencies/entities/argument.py) |
| `Signature` | [`orionis.introspection.dependencies.entities.signature`](../../dependencies/entities/signature.py) |

The eight names in the first row are available from the package root. Import the result entities from their defining modules when you need type annotations.

## Reflection targets and factories

`Reflection` exposes static factories that return specialized wrappers implementing the indicated contracts. The predicates shown here apply Orionis classifications or check abstractness. The [Reflection implementation](../../reflection.py) also lists the `inspect`-style predicates for types, callables, generators, coroutines, descriptors, code, frames, and traceback objects. See [reflection workflows](reflection.md).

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

## Callables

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

Use `getSignature()` for the Python call shape and `getDependencies()` for Orionis metadata. `getDocstring()` returns an empty string when the callable has no docstring. Source inspection can fail when no source is available. See [ReflectionCallable](../../callables/reflection.py).

## Concrete classes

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

The member selectors listed here have additional protected and private variants. Method lists also have class, static, sync, and async selectors. Use `.getMethodSignature()` or `.getConstructorSignature()` for `inspect.Signature`, and `.methodSignature()` or `.constructorSignature()` for dependency metadata. See [ReflectionConcrete](../../concretes/reflection.py).

## Abstract classes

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

Use this wrapper for classes with remaining abstract members. Attribute changes and method removal can change the class's abstractness. See [ReflectionAbstract](../../abstract/reflection.py).

## Instances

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

The wrapper requires an eligible instance of a class defined in an importable module. With no instance override, `removeMethod()` can delete the definition from the class and affect other instances. See [ReflectionInstance](../../instances/reflection.py).

## Dependency signatures

```text
ReflectDependencies(target: object | None = None)
constructorSignature() -> Signature
methodSignature(method_name: str) -> Signature
callableSignature() -> Signature
```

`ReflectDependencies` inspects a target selected at construction. `constructorSignature()` reads `__init__`. A missing named method raises `AttributeError`, an invalid callable target raises `TypeError`, and an unavailable signature can cause `ValueError`. See [ReflectDependencies](../../dependencies/reflection.py) and [dependency workflows](dependencies-and-discovery.md).

### Signature and argument entities

`Signature` groups `Argument` values by name in `resolved`, `unresolved`, and `ordered`. A frozen dataclass protects the field bindings. Treat its dictionaries as read-only because cached results can be shared.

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

`Argument` exposes `name`, `resolved`, `module_name`, `class_name`, `type`, `full_class_path`, `is_keyword_only` (defaults to `False`), `is_schema` (defaults to `False`), and `default` (defaults to `None`). A resolved forward name can still lack an injectable runtime type. `getPositionalOnly()` includes every recorded parameter that is not keyword-only. Keep `inspect.Signature` for distinguishing `/` parameters. See [Argument](../../dependencies/entities/argument.py) and [Signature](../../dependencies/entities/signature.py).

## Imported modules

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

The member maps describe the imported namespace and can include imported classes or functions. The visibility selectors apply to classes, constants and functions, with sync and async selectors for functions. `getImports()` lists attributes whose values are modules. See [ReflectionModule](../../modules/reflection.py).

The five reflection wrappers support `wrapper[key]`, assignment, membership and deletion for their in-memory caches. Use `clearCache()` after external changes to the reflected target. See [cache behavior](reflection.md).

## Discovery and class loading

```text
discoverModules(base_path: Path, target_path: Path) -> set[str]
loadClass(module_path: str | None = None, class_name: str | None = None, *, metadata: dict[str, str] | None = None) -> type
fileImportsAny(file_path: Path, target_modules: set[str], *, allow_empty: bool = False) -> bool
discoverFrozenDataclasses(modules: set[str]) -> set[tuple[str, str, str, type[Any]]]
```

`loadClass()` accepts explicit module and class names or metadata containing `module` and `class` when both explicit arguments are omitted. Failed imports or invalid class metadata raise errors. `discoverModules()` enumerates names and `fileImportsAny()` parses source. `loadClass()` and `discoverFrozenDataclasses()` import Python code. See [ModuleInspector](../../modules/inspector.py) and [discovery workflows](dependencies-and-discovery.md).
