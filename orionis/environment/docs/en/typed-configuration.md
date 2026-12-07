# Read and convert environment values

Use `env(key, default)` or `Env.get(key, default)` in application configuration. Both read the current process environment and apply the same conversion rules. Public variable names must match `[A-Z][A-Z0-9_]*`. See the [operations guide](operations-and-reference.md) for dotenv loading, interpolation, precedence, and file-backed changes.

## How a read chooses the value

1. If the key is absent from the process environment, Orionis returns the supplied default unchanged. The default is `None` if omitted.
2. A present empty value or a value matching `none`, `null`, `nan`, or `nil` returns `None`. Null markers ignore case and surrounding whitespace. A value made only of spaces stays a string when it reaches the process unchanged.
3. Plain `true` and `false` become booleans, ignoring case and surrounding whitespace. Bare `on` stays text and bare `1` is a number. Use `bool:` to select the boolean vocabulary below.
4. If the text before the first colon matches a supported prefix, Orionis applies the corresponding conversion. Prefixes on reads ignore case and surrounding whitespace. Errors from a recognized prefix propagate to the caller.
5. Orionis tries `ast.literal_eval()` for other values, so numbers and Python literal containers can become native values. Values that cannot be parsed remain strings, including ordinary strings with unrecognized prefixes.

A default only handles an absent key. An empty value, explicit null marker, or invalid typed value follows its own conversion rule. Choose a type prefix when an identifier such as `007` or text such as `false` must stay a string. In a dotenv file, write `CODE=str:007` or `LABEL=str:false`. Dotenv quotes delimit the file value before Orionis interprets it. To preserve text containing a recognized prefix, use an outer `str:`, as in `LABEL=str:int:7`. The result is the string `"int:7"`.

This example selects a disposable dotenv file in a fresh process, then makes only process-local changes to demonstrate reads and defaults.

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

## Supported typed prefixes

| Prefix | Read result |
| --- | --- |
| `str:` | String with leading payload whitespace removed. Trailing payload whitespace is preserved if it reaches the process. An empty payload returns `""`. |
| `int:`, `float:` | Python `int` or `float`. Empty or invalid numeric text raises `ValueError`. |
| `bool:` | True for `true`, `1`, `yes`, `on`, or `enabled`. False for `false`, `0`, `no`, `off`, or `disabled`. Matching ignores case and surrounding whitespace. Other spellings raise `ValueError`. |
| `list:`, `dict:`, `tuple:`, `set:` | A value of the declared type parsed as a Python literal. Examples include `list:["mail", "queue"]`, `dict:{"cache": True}`, `tuple:("mail",)`, and `set:{1, 2}`. Invalid literals raise `ValueError`. A valid literal with the wrong shape raises `TypeError` for `list:` and `ValueError` for the other containers. |
| `path:` | A normalized path string with forward slashes. Reading a relative stored path keeps it relative. Path conversion on write expands `~` and anchors relative paths to the current working directory. |
| `base64:` | Strict Base64 decoding. Valid UTF-8 becomes a string, other decoded data stays `bytes`, and an empty payload returns `""`. Invalid Base64 raises `ValueError`. |

## Choose how to write a value

- With no type hint, `Env.set()` stores `None` as `null`, strips surrounding whitespace from strings, writes booleans as lowercase text, and uses `repr()` for lists, dictionaries, tuples, and sets. It writes numbers and other objects using `str()`. Reading the stored text applies inference again.
- With a hint, `Env.set(key, value, type_hint)` serializes to a typed entry. Use an `EnvironmentValueType` member such as `EnvironmentValueType.INT` or a case-insensitive string such as `"INT"`. Hint names passed as strings must have no surrounding whitespace. Explicit hints accept input values of type `str`, `bool`, `int`, `float`, `list`, `dict`, `tuple`, or `set`. The selected converter can impose narrower requirements. For instance, `"dict"` requires a dictionary input. An unknown string hint raises `RuntimeError`, an unsupported input or hint type raises `TypeError`, and a failed conversion raises `ValueError`.
- To store literal text that starts with a recognized prefix, pass a preformatted token such as `"str:int:7"` as the value without a hint. If passing the explicit `"str"` hint, keep the outer `str:` in the value as well. The caster consumes an existing recognized prefix before converting its payload. For example, `Env.set(key, "int:7", "str")` reads back as `"7"`.

## Convert values without accessing dotenv

`EnvironmentCaster(value).to(hint)` returns typed storage text. It accepts a lowercase hint or an `EnvironmentValueType` member. `EnvironmentCaster.parseTyped(text)` reads a prefixed string, while `EnvironmentCaster(text).get()` can also return an untyped string without the automatic inference of `Env.get()`.

The direct caster also accepts a `Path` for `path` and binary `bytes` for `base64`. With `base64`, valid encoded input is preserved and other input is encoded. Use an explicit Base64 encoding step if plain text might itself be valid Base64. Treat encoded secrets as plaintext for storage and access control.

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

[API reference](api-reference.md) · [Module index](README.md) · [Español](../es/typed-configuration.md)
