# Entidades y estructuras de datos

[Manual](README.md) · [English](../en/entities-and-structures.md)

Usa una dataclass para representar un resultado de aplicación con campos conocidos; `BaseEntity` añade serialización recursiva y metadatos. Usa `DotDict` o `StdClass` cuando las claves se conocen durante la ejecución. Estas utilidades no validan datos externos como un Schema. Los ejemplos son independientes entre sí.

## Flujos de trabajo comunes

### Definir una entidad serializable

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

### Admitir opciones adicionales

El `@dataclass` ordinario del ejemplo genera su propio constructor. Para
admitir argumentos adicionales públicos, usa `@dataclass(init=False)` en
cada subclase que deba heredar `BaseEntity.__init__`. Solo acepta argumentos
por nombre, comprueba los campos obligatorios, inicializa valores o fábricas
predeterminados y llama a `__post_init__` para la validación de la subclase.
El llamador no puede pasar **campos** con `init=False`. Los extras requieren
un diccionario de instancia y nombres públicos que sean identificadores
Python, no palabras reservadas ni miembros de clase. Una entrada inválida
al constructor produce `TypeError`.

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

`toDict()` incluye extras públicos incluso en entidades anidadas;
`dataclasses.asdict` solo enumera los campos declarados.
`getFields(*, include_dynamic=False)` devuelve una lista de diccionarios
con `name`, `types`, `default` y `metadata`. Describe los campos, no sus
valores actuales. Al describir valores predeterminados puede ejecutar sus
fábricas; evita que tengan efectos secundarios indeseados.

### Elegir entre DotDict y StdClass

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

`DotDict.get(key, default)` devuelve el valor predeterminado sin cambios cuando falta la clave y no lo inserta. `copy()` copia profundamente el contenido mutable, incluidas listas anidadas, conservando las referencias compartidas y los ciclos dentro de la copia. `MISSING` conserva su identidad canónica al copiarlo superficialmente, copiarlo profundamente y serializarlo con pickle.

`DotDict` envuelve diccionarios anidados al acceder por atributo o con
`get()`. Usa corchetes para claves que coincidan con métodos de `dict`.
`export()` reconstruye los miembros que son diccionarios, pero no copia
listas en profundidad; usa `copy()` para obtener independencia. Con
`MISSING` de `orionis.support.types`, `settings.get("key", MISSING) is MISSING`
distingue una clave ausente de un `None` almacenado.

`StdClass.toDict()` devuelve una copia superficial. `update(**kwargs)` y
`remove(*attributes)` modifican la instancia y devuelven `None`; eliminar
un nombre ausente lanza `AttributeError`. Su hash depende de los atributos
actuales; no los modifiques mientras el objeto sea clave de diccionario
o miembro de un conjunto.

### Congelar instantáneas de configuración

```python
from types import MappingProxyType

from orionis.support.structures.freezer import FreezeThaw

source = {"hosts": ["a.example", "b.example"], "options": {"tls": True}}
frozen = FreezeThaw.freeze(source)

assert isinstance(frozen, MappingProxyType)
assert frozen["hosts"] == ("a.example", "b.example")
assert FreezeThaw.thaw(frozen) == source
```

`FreezeThaw.freeze()` conserva referencias compartidas y ciclos que pasan por diccionarios, incluidos ciclos entre diccionarios y listas. Los ciclos formados solo por listas y tuplas producen `ValueError`, porque las tuplas congeladas no pueden representar ese ciclo. Un `MappingProxyType` de entrada ya se considera congelado y se devuelve sin cambios; no se inspecciona su contenido mutable existente. Los demás tipos de objeto conservan su identidad. `thaw()` construye diccionarios y listas mutables conservando las referencias del grafo.

A diferencia de la congelación, `BaseEntity.toDict()` convierte los enums a
sus valores de forma recursiva en dataclasses, claves y valores de diccionarios,
listas y tuplas. Para otras hojas usa `deepcopy`, no un codificador JSON.
Cada clase mantiene su propia caché de metadatos; las clases temporales pueden
recolectarse incluso con anotaciones que las referencien.

## Fuentes y siguientes pasos

[base.py](../../entities/base.py) · [dot_dict.py](../../types/dot_dict.py) · [std.py](../../types/std.py) · [freezer.py](../../structures/freezer.py)

[Volver al índice del módulo](README.md).
