# Runtime and release metadata

Use `orionis.metadata` when application code or tooling needs the identity of the framework it has imported. The constants are available before application startup and are shared across requests. See the [API reference](api-reference.md) for the exported names.

## Read the runtime and distribution versions

Use `VERSION` to display the version of the framework code in use. Query `importlib.metadata.version(NAME)` to read the version recorded by the installed distribution. Python can import a checkout before an installed copy on its import path. A checkout can also be importable on its own. Compare the values and inspect `orionis.__file__` to identify the imported copy.

```python
from importlib.metadata import PackageNotFoundError, version

import orionis
from orionis.metadata import NAME, VERSION

try:
    installed_version = version(NAME)
except PackageNotFoundError:
    installed_version = None

print(
    {
        "imported_from": orionis.__file__,
        "runtime_version": VERSION,
        "installed_version": installed_version,
    }
)
```

The repository tests require three numeric components for `VERSION`. Convert the components to integers when comparing framework releases in that format. Use a PEP 440-aware comparison from your packaging tooling for arbitrary distribution versions.

## Check the Python floor

`PYTHON_REQUIRES` is a `(major, minor)` tuple. Compare it to the matching prefix of `sys.version_info`. The application checks the floor when its singleton first initializes. Installation tools enforce `[project].requires-python` from the distribution metadata. See the [application guard](../../../foundation/application.py) and [project manifest](../../../../pyproject.toml).

```python
import sys

from orionis.metadata import PYTHON_REQUIRES

minimum = ".".join(map(str, PYTHON_REQUIRES))
if sys.version_info[:2] < PYTHON_REQUIRES:
    raise RuntimeError(f"Orionis requires Python {minimum} or later")
```

## Use metadata in output and diagnostics

| Consumer | How it uses the values |
| --- | --- |
| [About command](../../../console/commands/support/about.py) | Displays the framework version, description, maintainer, Python floor, and documentation and repository URLs. |
| [Server launcher](../../../console/commands/serve/launch.py) | Sets `ORIONIS_FRAMEWORK_VERSION` and `ORIONIS_PYTHON_VERSION_REQUIRED` for server subprocesses. |
| [Template globals](../../../view/globals/version.py) | Returns `VERSION` from `framework_version()` and the running interpreter's version from `python_version()`. |
| [Default HTTP exception pages](../../../http/default/responses.py) | Adds the framework version to the diagnostic context. |

Use `DOCS`, `FRAMEWORK`, and `SKELETON` for project links. Use `API` when a caller needs the configured PyPI JSON endpoint. The caller owns the request and error handling.

```python
from urllib.parse import urlsplit

from orionis.metadata import API, DOCS, FRAMEWORK, NAME, SKELETON

links = {"documentation": DOCS, "framework": FRAMEWORK, "skeleton": SKELETON}
assert all(urlsplit(url).scheme == "https" for url in links.values())
assert API == f"https://pypi.org/pypi/{NAME}/json"
```

## Check release consistency from the checkout

When preparing a release, compare the runtime values with the manifest's `[project]` table. The metadata tests check the shared identity fields, Python floor, and documentation and repository links. Run this example from the repository root.

```python
from pathlib import Path
import tomllib

from orionis import metadata

with Path("pyproject.toml").open("rb") as source:
    project = tomllib.load(source)["project"]

assert project["name"] == metadata.NAME
assert project["version"] == metadata.VERSION
assert project["description"] == metadata.DESCRIPTION
assert project["requires-python"] == ">=" + ".".join(map(str, metadata.PYTHON_REQUIRES))
assert project["authors"][0]["name"] == metadata.AUTHOR
assert project["authors"][0]["email"] == metadata.AUTHOR_EMAIL
assert project["urls"]["Homepage"] == metadata.FRAMEWORK
assert project["urls"]["Repository"] == metadata.FRAMEWORK
assert project["urls"]["Documentation"] == metadata.DOCS
```

The runtime package reads its metadata from `framework.py`. In a regular wheel build, `setup.py` also copies the manifest into the `orionis` package. The repository tests use the checkout-root manifest. They skip the manifest checks when that file is unavailable. See the [build command](../../../../setup.py) and [metadata tests](../../../../tests/metadata/test_framework.py).

[Module index](README.md) · [Español](../es/runtime-and-release.md)
