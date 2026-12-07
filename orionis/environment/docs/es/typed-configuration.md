# Leer y convertir valores de entorno

Usa `env(key, default)` o `Env.get(key, default)` en la configuración de la aplicación. Ambos leen el entorno del proceso actual y aplican las mismas reglas de conversión. Los nombres de variables de la API pública deben cumplir el patrón `[A-Z][A-Z0-9_]*`. Consulta la [guía de operaciones](operations-and-reference.md) para ver la carga de dotenv, la interpolación, la precedencia y los cambios persistentes.

## Cómo se obtiene el valor de una lectura

1. Si la clave no existe en el entorno del proceso, Orionis devuelve el valor predeterminado tal como se recibió. Si se omite, devuelve `None`.
2. Si la clave existe con un valor vacío o con `none`, `null`, `nan` o `nil`, el resultado es `None`. Los marcadores nulos ignoran mayúsculas y espacios en los extremos. Un valor compuesto solo por espacios permanece como cadena si llega intacto al proceso.
3. Los valores sin prefijo `true` y `false` se convierten en booleanos y también ignoran mayúsculas y espacios en los extremos. `on` queda como texto y `1` como número. Usa el prefijo `bool:` para aplicar las demás formas de la tabla.
4. Si el texto anterior al primer carácter `:` coincide con un prefijo admitido, Orionis aplica la conversión correspondiente. Al leer, los prefijos ignoran mayúsculas y espacios en los extremos. Los errores de conversión de un prefijo reconocido se propagan al llamador.
5. Para los demás valores, Orionis prueba `ast.literal_eval()`, que puede devolver números y colecciones literales de Python. Los valores que no se pueden interpretar se conservan como cadenas, incluido el texto ordinario con un prefijo desconocido.

El valor predeterminado solo se usa si falta la clave. Un valor vacío, un marcador nulo o un valor tipado inválido sigue su propia regla de conversión. Usa un prefijo de tipo para conservar como cadenas identificadores como `007` o valores como `false`. En un archivo dotenv, escribe `CODE=str:007` o `LABEL=str:false`. Las comillas de dotenv delimitan el valor del archivo antes de que Orionis lo interprete. Para conservar un texto que contiene un prefijo reconocido, añade un `str:` al principio, como en `LABEL=str:int:7`. El resultado es la cadena `"int:7"`.

Este ejemplo selecciona un archivo dotenv desechable en un proceso nuevo y solo modifica el entorno del proceso para demostrar las lecturas y los valores predeterminados.

```python
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orionis.environment import Env, env
from orionis.environment.core.dot_env import DotEnv
from orionis.environment.enums import EnvironmentValueType

# Run as a separate program so this is the first DotEnv construction.
with TemporaryDirectory() as directory, patch.dict(os.environ):
    DotEnv(str(Path(directory) / ".env"))
    key = "ORIONIS_DOC_VALUE"
    os.environ.pop(key, None)
    default = object()

    assert env(key, default) is default
    Env.set(key, "007", EnvironmentValueType.STR, only_os=True)
    assert env(key) == "007"
    Env.set(key, "on", "bool", only_os=True)
    assert Env.get(key) is True

    os.environ[key] = ""
    assert env(key, default) is None
    os.environ[key] = "str:"
    assert env(key, default) == ""

    os.environ[key] = "int:invalid"
    try:
        Env.get(key, default)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected invalid typed value to raise")
```

## Prefijos de tipo admitidos

| Prefijo | Resultado de la lectura |
| --- | --- |
| `str:` | Cadena sin los espacios iniciales del valor. Conserva los espacios finales si llegan al proceso. Un valor vacío devuelve `""`. |
| `int:`, `float:` | `int` o `float` de Python. El texto vacío o numéricamente inválido produce `ValueError`. |
| `bool:` | Verdadero para `true`, `1`, `yes`, `on` o `enabled`. Falso para `false`, `0`, `no`, `off` o `disabled`. Se ignoran mayúsculas y espacios en los extremos. Cualquier otra forma produce `ValueError`. |
| `list:`, `dict:`, `tuple:`, `set:` | Valor del tipo declarado interpretado como literal de Python. Algunos ejemplos son `list:["mail", "queue"]`, `dict:{"cache": True}`, `tuple:("mail",)` y `set:{1, 2}`. Un literal inválido produce `ValueError`. Un literal válido de un tipo distinto produce `TypeError` para `list:` y `ValueError` para los demás contenedores. |
| `path:` | Ruta normalizada en forma de cadena con barras inclinadas. Una ruta relativa permanece relativa al leerla. Al escribir con el tipo `path`, la conversión expande `~` y antepone el directorio de trabajo a las rutas relativas. |
| `base64:` | Decodificación Base64 estricta. Los datos UTF-8 válidos se devuelven como cadena, los demás como `bytes` y un valor vacío como `""`. Un Base64 inválido produce `ValueError`. |

## Elegir cómo escribir un valor

- Sin un tipo explícito, `Env.set()` guarda `None` como `null`, quita los espacios de los extremos de las cadenas, escribe los booleanos en minúsculas y usa `repr()` para listas, diccionarios, tuplas y conjuntos. Escribe los números y los demás objetos mediante `str()`. Al leer el texto almacenado se vuelven a aplicar las reglas de inferencia.
- Con un tipo explícito, `Env.set(key, value, type_hint)` serializa el valor con su prefijo. Usa un miembro de `EnvironmentValueType`, como `EnvironmentValueType.INT`, o una cadena que ignora las mayúsculas, como `"INT"`. Los nombres pasados como cadenas deben escribirse sin espacios en los extremos. Los tipos explícitos admiten valores de entrada `str`, `bool`, `int`, `float`, `list`, `dict`, `tuple` o `set`. Cada conversión puede aplicar restricciones adicionales. Por ejemplo, `"dict"` exige un diccionario. Un nombre de tipo desconocido produce `RuntimeError`, un tipo de entrada o de argumento no admitido produce `TypeError` y una conversión fallida produce `ValueError`.
- Para guardar texto literal que empieza por un prefijo reconocido, pasa un valor preformateado como `"str:int:7"` sin tipo explícito. Si pasas el tipo explícito `"str"`, conserva también el `str:` exterior en el valor. El conversor consume un prefijo existente antes de convertir su contenido. Por ejemplo, `Env.set(key, "int:7", "str")` se lee como `"7"`.

## Convertir valores sin acceder a dotenv

`EnvironmentCaster(value).to(hint)` devuelve texto con un prefijo de tipo. Admite nombres de tipo en minúsculas o miembros de `EnvironmentValueType`. `EnvironmentCaster.parseTyped(text)` lee una cadena con prefijo. `EnvironmentCaster(text).get()` también puede devolver una cadena sin tipo explícito sin aplicar la inferencia automática de `Env.get()`.

El conversor directo también admite `Path` para `path` y `bytes` binarios para `base64`. En `base64`, conserva una entrada que ya es Base64 válido y codifica las demás. Codifica primero de manera explícita si el texto original podría ser Base64 válido. Protege los secretos codificados igual que el texto en claro al almacenarlos y controlar su acceso.

```python
from pathlib import Path

from orionis.environment.dynamic.caster import EnvironmentCaster

stored = EnvironmentCaster({"workers": 4}).to("dict")
assert stored == "dict:{'workers': 4}"
assert EnvironmentCaster.parseTyped(stored) == {"workers": 4}

binary = b"\xff\x00"
encoded = EnvironmentCaster(binary).to("base64")
assert EnvironmentCaster.parseTyped(encoded) == binary

path = Path("assets") / "images"
stored_path = EnvironmentCaster(path).to("path")
assert EnvironmentCaster.parseTyped(stored_path) == (Path.cwd() / path).as_posix()
assert EnvironmentCaster.parseTyped("path:assets/images") == "assets/images"
```

[Referencia de API](api-reference.md) · [Índice del módulo](README.md) · [English](../en/typed-configuration.md)
