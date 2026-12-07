# Inspect classes, callables, and instances

Import `Reflection` from `orionis.introspection`. Its static methods select a reflector synchronously and work before the application boots. The same package exports the concrete reflector classes.

| Entry point | Use it for |
| --- | --- |
| `Reflection.callable(fn)` | Python functions, lambdas, and bound methods. The code-bearing callable path also expects name and module metadata. |
| `Reflection.concrete(cls)` | Supported concrete user-defined classes. Validation excludes built-in classes, abstract classes, recognized generic, protocol and typing constructs, and classes with `abc.ABC` as a direct base. |
| `Reflection.abstract(cls)` | Classes for which `inspect.isabstract()` is true. |
| `Reflection.instance(value)` | Existing instances whose class is outside the `builtins`, `abc`, and `__main__` modules. |
| `Reflection.module(name)` | Importing and inspecting a named module. See [dependencies and discovery](dependencies-and-discovery.md). |

Use the predicates to classify an object. `isAbstract()` follows `inspect.isabstract()`, while `isConcreteClass()` applies the concrete reflector's validation. `isInstance()` can return true for an instance defined in `__main__`, where `Reflection.instance()` raises `ValueError`. The class and callable reflectors raise `TypeError` for inputs outside their supported categories. See the [API reference](api-reference.md) for predicates and signatures.

## Inspect a callable

```python
from orionis.introspection import Reflection


def greet(name: str, punctuation: str = "!") -> str:
    """Build a greeting."""
    return f"Hello, {name}{punctuation}"


reflected = Reflection.callable(greet)
assert reflected.getCallable() is greet
assert reflected.getName() == "greet"
assert reflected.getDocstring() == "Build a greeting."
assert list(reflected.getSignature().parameters) == ["name", "punctuation"]

greet.__defaults__ = ("?",)
reflected.clearCache()
assert reflected.getSignature().parameters["punctuation"].default == "?"
```

`getSignature()` returns Python's `inspect.Signature`. `getDependencies()` returns Orionis dependency metadata. Class reflectors offer `getMethodSignature()` for inspection, and `methodSignature()` and `constructorSignature()` for injection metadata. When a native deferred annotation cannot be resolved, inspection retains it as an `annotationlib.ForwardRef`. See [dependency signatures](dependencies-and-discovery.md).

## Classify members

Concrete and abstract reflectors build their lists from the class's own declarations. The instance reflector lists properties declared on the instance's class and also considers accessible inherited methods and callables stored directly on the instance. Its attribute lists use stored instance values, including populated inherited slots, and omit callable values.

Use `getPublic*()`, `getProtected*()` and `getPrivate*()` for visibility. Method selectors distinguish instance, class and static methods. `Async` selectors use `inspect.iscoroutinefunction()`. Use `Reflection.isAsyncGenFunction()` to identify an async generator function. Special methods such as `__init__` have their own `getDunderMethods()` list, also available as `getMagicMethods()`. The corresponding attribute selectors handle dunder data.

Private members use their source name, such as `__task`. The reflector recognizes the exact mangling prefix, with leading underscores stripped from the class name. A class whose name contains only underscores uses the original private name. Renaming a class leaves existing mangled members under their original prefix.

```python
from orionis.introspection import Reflection


class Worker:
    category = "demo"

    def run(self, value: int) -> int:
        return value + 1

    async def stop(self) -> None:
        return None

    @staticmethod
    def __format(value: int) -> str:
        return str(value)


reflected = Reflection.concrete(Worker)
assert reflected.getAttribute("category") == "demo"
assert reflected.getPublicSyncMethods() == ["run"]
assert reflected.getPublicAsyncMethods() == ["stop"]
assert reflected.getPrivateStaticMethods() == ["__format"]
assert list(reflected.getMethodSignature("run").parameters) == ["self", "value"]
```

## Inspect an abstract class

`Reflection.abstract()` can inspect the signature of an abstract member without constructing the class. `setAttribute()` and the removal methods mutate the abstract class and update Python's abstract-method state. If an external change alters which methods are abstract, update that state with `abc.update_abstractmethods()` and clear the reflector's cache.

```python
from abc import ABC, abstractmethod

from orionis.introspection import Reflection


class Store(ABC):
    @abstractmethod
    def fetch(self, key: str) -> bytes:
        """Read a value by key."""


reflected = Reflection.abstract(Store)
assert reflected.getClass() is Store
assert reflected.hasMethod("fetch")
assert reflected.getMethodSignature("fetch").return_annotation is bytes
```

## Inspect and modify an instance

Use an instance of a class defined in an imported module. Attribute and method setters act on the object. Assigning a callable through `setMethod()` stores it as an instance attribute, so Python leaves its arguments just as supplied. `removeMethod()` deletes an instance dictionary override when present. Otherwise, it attempts to delete the method on the instance's class, which can affect other instances. An inherited method can appear in the lists and still be unavailable for removal from the subclass.

```python
from types import SimpleNamespace

from orionis.introspection import Reflection


worker = SimpleNamespace(label="demo")
reflected = Reflection.instance(worker)
assert reflected.getPublicAttributes() == {"label": "demo"}
assert reflected.setMethod("double", lambda value: value * 2)
assert list(reflected.getMethodSignature("double").parameters) == ["value"]
assert worker.double(3) == 6
reflected.removeMethod("double")
assert not reflected.hasMethod("double")
```

Use `getPropertySignature()` or `getPropertyDocstring()` to inspect a property getter. `getProperty()` can execute the getter. The instance reflector reads the property on the object, while the concrete reflector calls the getter with the class as receiver. Use the instance reflector to read a property backed by instance state.

## Source and cache lifecycle

Source and file lookup depend on the reflected object's Python metadata. Concrete and instance source lookups can return `None`. An unavailable file can raise `ValueError` for concrete and abstract classes or return `None` for instances. The abstract source lookup raises `ValueError` when the definition is unavailable. Callable source lookup translates `OSError` to `AttributeError`, and its file lookup can propagate `TypeError`.

The reflector caches results locally. Wrapper mutations invalidate their affected results. Call `clearCache()` after an external change to attributes, defaults, signatures, or identity. For these four reflectors it also clears shared dependency signature caches and registered invocation plans. Clear each existing reflector whose local results need to be refreshed. Treat returned lists and dictionaries as metadata and coordinate any mutation of a shared object with its consumers.

See the [callable](../../callables/reflection.py), [concrete](../../concretes/reflection.py), [abstract](../../abstract/reflection.py), and [instance](../../instances/reflection.py) implementations, plus the tests for [member classification](../../../../tests/introspection/test_member_regressions.py), [deferred annotations](../../../../tests/introspection/test_deferred_annotations.py), and [cache invalidation](../../../../tests/introspection/test_cache_invalidation.py).

[Module index](README.md) · [Español](../es/reflection.md)
