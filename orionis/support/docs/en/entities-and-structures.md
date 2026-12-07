# Entities and data structures

[Manual](README.md) · [Español](../es/entities-and-structures.md)

Use a dataclass for an application result with known fields; `BaseEntity` adds recursive serialization and metadata. Use `DotDict` or `StdClass` when keys are determined at runtime. These utilities do not validate untrusted input like a Schema. The examples are independent of one another.

## Common workflows

### Define a serializable entity

```python
from dataclasses import dataclass, field
from enum import Enum

from orionis.support.entities import BaseEntity


class Status(Enum):
    ACTIVE = "active"


@dataclass
class Account(BaseEntity):
    name: str
    status: Status = Status.ACTIVE
    tags: list[str] = field(default_factory=list)


account = Account("Ada", tags=["admin"])
assert account.toDict() == {
    "name": "Ada",
    "status": "active",
    "tags": ["admin"],
}
assert [item["name"] for item in account.getFields()] == ["name", "status", "tags"]
```

### Accept additional settings

The ordinary `@dataclass` above generates its own constructor. For typed
settings that also accept public extra keywords, use `@dataclass(init=False)`
on each subclass meant to inherit `BaseEntity.__init__`. It takes keyword
arguments only, checks required fields, initializes defaults/factories,
and calls `__post_init__` for subclass validation. `init=False` **fields**
cannot be passed by the caller. Extras require an instance dictionary and
must be public Python identifiers, not keywords or existing class members.
Invalid constructor input raises `TypeError`.

```python
from dataclasses import dataclass
from enum import Enum
from orionis.support.entities import BaseEntity


class Stage(Enum):
    READY = "ready"


@dataclass(init=False)
class Options(BaseEntity):
    enabled: bool = True


options = Options(labels={Stage.READY: [Stage.READY]})
assert options.toDict() == {"enabled": True, "labels": {"ready": ["ready"]}}
assert [f["name"] for f in options.getFields()] == ["enabled"]
assert options.getFields(include_dynamic=True)[-1]["metadata"] == {"dynamic": True}
```

`toDict()` includes public extras even on nested entities; `dataclasses.asdict`
only enumerates declared fields. `getFields(*, include_dynamic=False)` returns
a list of dictionaries with `name`, `types`, `default` and `metadata`.
It describes fields, not their current values. Factories may run when
describing defaults; keep them free of unwanted side effects.

### Choose between DotDict and StdClass

```python
from orionis.support.types import DotDict, StdClass

settings = DotDict({"mail": {"driver": "smtp"}})
assert settings.mail.driver == "smtp"
assert settings.unknown is None

user = StdClass(name="Ada", active=True)
user.update(role="admin")
assert user.toDict()["role"] == "admin"
assert settings.export() == {"mail": {"driver": "smtp"}}
```

`DotDict.get(key, default)` returns the default unchanged when the key is absent and does not insert it. `copy()` deeply copies mutable contents, including nested lists, while retaining shared references and cycles within the copy. `MISSING` preserves its canonical identity through shallow copy, deep copy and pickle round trips.

`DotDict` wraps plain nested dictionaries lazily on attribute access or
`get()`. Use brackets for keys colliding with dict methods. `export()` rebuilds
dictionary-valued members, but does not deep-copy lists; use `copy()` for
independence. Use `settings.get("key", MISSING) is MISSING` with `MISSING`
from `orionis.support.types` to distinguish absence from a stored `None`.

`StdClass.toDict()` makes a shallow copy. `update(**kwargs)` and
`remove(*attributes)` mutate and return `None`; removing an absent name raises
`AttributeError`. Its hash depends on current attributes; do not mutate them
while the object is a dictionary key or set member.

### Freeze configuration snapshots

```python
from types import MappingProxyType

from orionis.support.structures.freezer import FreezeThaw

source = {"hosts": ["a.example", "b.example"], "options": {"tls": True}}
frozen = FreezeThaw.freeze(source)

assert isinstance(frozen, MappingProxyType)
assert frozen["hosts"] == ("a.example", "b.example")
assert FreezeThaw.thaw(frozen) == source
```

`FreezeThaw.freeze()` preserves shared references and cycles that pass through dictionaries, including dictionary/list cycles. Cycles made only of lists and tuples raise `ValueError`, because the frozen tuples cannot represent that cycle. An input `MappingProxyType` is already considered frozen and is returned unchanged; its existing mutable contents are not inspected. Other object types retain their identity. `thaw()` builds mutable dictionaries and lists while preserving graph references.

Unlike freezing, `BaseEntity.toDict()` recursively serializes enum values in
dataclasses, dictionary keys and values, lists and tuples. Other leaves go
through `deepcopy`, not JSON encoding. Each entity class owns its own field
metadata cache; temporary classes can be collected even with self-referential
field annotations.

## Evidence and next steps

[base.py](../../entities/base.py) · [dot_dict.py](../../types/dot_dict.py) · [std.py](../../types/std.py) · [freezer.py](../../structures/freezer.py)

[Return to the module index](README.md).
