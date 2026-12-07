# Metadata API reference

[Module index](README.md) · [Español](../es/api-reference.md)

Import constants directly from `orionis.metadata` or read them on `orionis.metadata.framework`. The package binds the same values under the names in `__all__`. [Package exports](../../__init__.py) · [Definitions](../../framework.py)

The source tree also contains [framework artwork](../../icon.svg) alongside the Python modules.

| Name | Type | Meaning |
| --- | --- | --- |
| `API` | `str` | PyPI JSON endpoint for the Orionis distribution. |
| `AUTHOR` | `str` | Maintainer's full name. |
| `AUTHOR_EMAIL` | `str` | Maintainer's contact email. |
| `DESCRIPTION` | `str` | Single-line summary of the framework. |
| `DOCS` | `str` | Documentation root URL. |
| `FRAMEWORK` | `str` | Main framework repository URL. |
| `NAME` | `str` | Distribution identifier `orionis`. |
| `PYTHON_REQUIRES` | `tuple[int, int]` | Minimum Python version as a `(major, minor)` pair. |
| `SKELETON` | `str` | Application skeleton repository URL. |
| `VERSION` | `str` | Numeric three-part release string for the loaded code. |

## Inspect the exports

```python
import orionis.metadata as metadata

assert len(metadata.__all__) == 10
for name in metadata.__all__:
    assert getattr(metadata, name) is getattr(metadata.framework, name)
```

Treat exported names as read-only. Python allows rebinding module attributes and previously imported names retain their existing values. For coordinated release changes, update the defining source and verify the corresponding package metadata. [Runtime and releases](runtime-and-release.md)

## Check URL structure locally

The four URL constants hold absolute HTTPS locations. Parse them to inspect their structure. The framework stores these values as literals.

```python
from urllib.parse import urlsplit

from orionis.metadata import API, DOCS, FRAMEWORK, NAME, SKELETON

locations = tuple(map(urlsplit, (API, DOCS, FRAMEWORK, SKELETON)))
assert all(url.scheme == "https" and url.hostname for url in locations)
assert locations[0].hostname == "pypi.org"
assert locations[0].path == f"/pypi/{NAME}/json"
```
