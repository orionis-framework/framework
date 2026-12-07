# Orionis metadata and compatibility

Import `orionis.metadata` to read the framework's identity, loaded-code version, Python compatibility floor, and project locations. The package re-exports values defined in `orionis.metadata.framework`. Reading them requires only normal Python module loading.

## Read the loaded framework version

```python
from orionis.metadata import NAME, PYTHON_REQUIRES, VERSION

minimum = ".".join(map(str, PYTHON_REQUIRES))
print(f"{NAME} {VERSION} requires Python {minimum} or newer.")
```

`VERSION` describes the framework code this process imported. `PYTHON_REQUIRES` is the minimum `(major, minor)` for running Orionis, currently `(3, 14)` in this checkout.

| Goal | Guide |
| --- | --- |
| Look up a constant's type, import, or meaning | [API reference](api-reference.md) |
| Check installed or checkout metadata and prepare a release | [Runtime and releases](runtime-and-release.md) |

Read the [Foundation manual](../../../foundation/docs/en/README.md) for initialization and the [Console manual](../../../console/docs/en/README.md) for command usage.

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
