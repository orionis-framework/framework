# Dependencies and module discovery

Use `ReflectDependencies` to describe a callable's arguments, `ModuleInspector` to discover or load application components, and `Reflection.module()` to inspect a module's current namespace. These tools are synchronous and work without booting an Orionis application.

## Dependency signatures

Pass a class or an instance to `ReflectDependencies(target)` for `constructorSignature()` or `methodSignature(name)`. Use `callableSignature()` for a callable and `Reflection.callable(fn).getSignature()` when you need Python's `inspect.Signature`. A dependency signature throws away `*args` and `**kwargs` and omits the receiver that binding supplies. A free function's parameters named `self` or `cls` remain ordinary arguments. An unbound method passed as a callable still exposes its receiver.

A `Signature` groups `Argument` objects by name in `ordered`, `resolved`, and `unresolved`. Each argument carries its type, module and class names, dotted type path, default, and keyword-only and schema flags. The collector classifies explicit parameters in declaration order.

| Parameter | Dependency metadata |
| --- | --- |
| Declares a default, including `None` | Resolved. `type` comes from the default value and `default` holds that value. |
| Required, with a built-in type or without an annotation | Unresolved. The caller normally supplies the value. |
| Required, with a runtime application class | Resolved metadata. The container can select a binding or build the class according to its resolution rules. |
| Required, with a `msgspec.Struct` subclass | Resolved metadata with `is_schema=True`. Schema injection needs a payload in the relevant application scope. |
| Required, with an unavailable forward reference | The name is retained under `module_name="typing"` with `type is str`. These entries have `resolved=True`, but automatic type resolution needs an available type. |

```python
from msgspec import Struct

from orionis.introspection import ReflectDependencies


class Repository:
    pass


class Payload(Struct):
    title: str


def handler(
    repository: Repository,
    raw: str,
    /,
    tag,
    *extras,
    payload: Payload,
    limit=25,
    **options,
):
    return repository, raw, tag, payload, limit


signature = ReflectDependencies(handler).callableSignature()
assert list(signature.getAllOrdered()) == [
    "repository",
    "raw",
    "tag",
    "payload",
    "limit",
]
assert list(signature.getResolved()) == ["repository", "payload", "limit"]
assert list(signature.getUnresolved()) == ["raw", "tag"]
assert list(signature.getPositionalOnly()) == ["repository", "raw", "tag"]
assert signature.getKeywordOnly()["payload"].is_schema
assert signature.getKeywordOnly()["limit"].default == 25
```

`getKeywordOnly()` selects arguments marked keyword-only. `getPositionalOnly()` returns all fixed arguments that can be passed positionally, including positional-or-keyword arguments. Use `inspect.Signature.parameters` and `inspect.Parameter.POSITIONAL_ONLY` to identify a `/` parameter. `noArgumentsRequired()` tests whether the collected signature is empty. A signature containing only defaulted arguments can be called without arguments and still returns `False` from this predicate.

`Argument` and `Signature` are frozen dataclasses. The signature's dictionaries remain mutable and can be shared by cached results. Treat them as read-only. Use `toDict()`, `resolvedToDict()`, or `unresolvedToDict()` to obtain a shallow copy before editing a mapping. `arguments()` views the ordered items.

### Runtime annotations and caching

String annotations are evaluated against the callable's defining module when possible. On Python 3.14, native deferred annotation lookup can preserve an unavailable name as a `ForwardRef` in an inspect signature. Dependency metadata converts that reference to its name and a `str` placeholder. Keep injectable types importable at runtime or supply unresolved values explicitly. Inspect annotations from code you trust, since evaluation can execute Python expressions. See the [container guide](../../../container/docs/en/README.md) for invocation and injection.

```python
from annotationlib import ForwardRef

from orionis.introspection import ReflectDependencies, Reflection


def handler(missing: ExternalService, retries: int):
    return missing, retries


dependency = ReflectDependencies(handler).callableSignature().ordered["missing"]
assert (dependency.module_name, dependency.class_name) == ("typing", "ExternalService")
assert dependency.type is str and dependency.resolved
annotation = (
    Reflection.callable(handler).getSignature().parameters["missing"].annotation
)
assert isinstance(annotation, ForwardRef)
```

Two process-local LRU caches retain up to 1,024 entries each for inspect signatures and dependency signatures. Bound Python methods use their underlying function and binding mode as cache keys, so inspection does not retain each receiver. Unhashable callable objects can still be inspected. Prefer stable signatures. After intentional changes to defaults, annotations, or an explicit `__signature__`, call `clearCache()` on the corresponding [reflection wrapper](reflection.md) before inspecting or invoking the target again. This invalidation does not coordinate with concurrent mutation or calls.

An absent method raises `AttributeError`. `callableSignature()` raises `TypeError` for a non-callable. A target whose signature cannot be inspected raises `ValueError`.

## Discover files, then import a selected component

| Operation | Result |
| --- | --- |
| `ModuleInspector.discoverModules(base_path, target_path)` | A set of dotted names relative to the resolved base. Nested `__init__.py` files contribute their package name. |
| `ModuleInspector.fileImportsAny(file_path, target_modules, allow_empty=False)` | A Boolean check of exact module names in `import` and `from ... import ...` AST nodes. For relative imports, the check compares the module part without resolving the leading dots. |
| `ModuleInspector.loadClass(module_path, class_name)` or `loadClass(metadata=...)` | The current class attribute. Provide both names explicitly or omit both and pass a mapping with `module` and `class` keys. A read-only mapping created with `MappingProxyType` is accepted. |
| `ModuleInspector.discoverFrozenDataclasses(modules)` | A set of `(file_stem, dotted_module, attribute_name, class_type)` tuples for frozen dataclasses declared and decorated in those modules. |

Discovery returns an empty set for an absent target. It raises `ValueError` for a target outside the resolved base and propagates a traversal `OSError`. It excludes `__pycache__` and `site-packages` and skips `.env`, `.venv`, `env`, and `venv` directories with a `pyvenv.cfg` file. Treat results as candidates and sort if your workflow requires deterministic order. The application root must be on the import path before loading a candidate.

The AST check honors Python source encodings. A missing file, an empty target set, and invalid or undecodable source return `False`. `allow_empty=True` accepts an empty or whitespace-only file with a nonempty target set. The check detects syntactic imports anywhere in the file, including conditional branches. File I/O errors can propagate.

Filesystem discovery and AST parsing leave source code unexecuted. Class loading, module reflection, and frozen-dataclass discovery can execute module initialization. Use those operations with trusted, importable code. `loadClass()` uses Python's module cache and reads the current attribute each time. It raises `ImportError` for a failed import, `AttributeError` for a missing name, or `TypeError` if the attribute is not a class. Frozen-dataclass discovery wraps import and inspection failures in `RuntimeError`.

The following example uses the installed package tree and a standard library class.

```python
from pathlib import Path

import orionis.introspection
from orionis.introspection import ModuleInspector

package = Path(orionis.introspection.__file__).resolve().parent
root = package.parent.parent
modules = ModuleInspector.discoverModules(root, package)
assert {"orionis.introspection", "orionis.introspection.modules.inspector"} <= modules
source = package / "modules" / "inspector.py"
assert ModuleInspector.fileImportsAny(source, {"pathlib"})
assert not ModuleInspector.fileImportsAny(source, {"pathlib.Path"})
assert (
    ModuleInspector.loadClass(metadata={"module": "pathlib", "class": "Path"}) is Path
)
```

## Inspect an imported module

`Reflection.module(name)` constructs a `ReflectionModule` from a dotted name. The wrapper groups the current namespace by member kind and name prefix. Classes and Python functions can include imported or re-exported names. Constants are non-callable values whose names pass `str.isupper()`. Sync and async function selectors use `inspect.iscoroutinefunction()`. `getImports()` returns namespace attributes holding module objects. Import analysis belongs to `fileImportsAny()`.

`getClass()` and `getConstant()` return `None` for an absent name. An invalid name or failed module import at construction raises `TypeError`. `getSourceCode()` reads the file with Python's encoding rules and raises `ValueError` when source cannot be read. `getFile()` can raise inspection errors for objects without an inspectable file.

Member dictionaries are cached per wrapper. `setClass()` and `removeClass()` mutate the actual module and clear that wrapper's cache, including classes, functions, constants, imports, source and user entries stored via the item protocol. After external changes, call `clearCache()` on each wrapper you reuse. Use mutations only on modules your code owns.

```python
from orionis.introspection import ModuleInspector, Reflection
from orionis.introspection.dependencies.entities.argument import Argument

name = "orionis.introspection.dependencies.entities.argument"
module = Reflection.module(name)
assert module.getClass("Argument") is Argument
assert module.getImports()["builtins"].__name__ == "builtins"
assert (
    "argument",
    name,
    "Argument",
    Argument,
) in ModuleInspector.discoverFrozenDataclasses({name})
```

Foundation finds frozen configuration entities. The console loader, migration discovery, and queue manager discover candidate modules from their configured paths. Use filesystem discovery during bootstrap or in tooling to keep synchronous walks away from active request handling.

See the [API reference](api-reference.md) for signatures. Compare the [dependency implementation](../../dependencies/reflection.py), [module inspector](../../modules/inspector.py), and [module reflection](../../modules/reflection.py). The tests cover [binding](../../../../tests/introspection/test_binding_regressions.py), [deferred annotations](../../../../tests/introspection/test_deferred_annotations.py), [signature caches](../../../../tests/introspection/dependencies/test_signature_cache.py), and [discovery](../../../../tests/introspection/modules/test_inspector.py).

[Module index](README.md) · [Español](../es/dependencies-and-discovery.md)
