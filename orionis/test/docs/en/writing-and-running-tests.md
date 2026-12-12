# Writing and running tests

[Manual](README.md) · [Español](../es/writing-and-running-tests.md)

## Quick start

Save this class in `tests/test_arithmetic.py` in the application being tested:

```python
from orionis.test import TestCase


class TestArithmetic(TestCase):
    async def testAddition(self) -> None:
        self.assertEqual(2 + 2, 4)
```

Run the suite from the application root with the project environment active.

```powershell
orionis tests --start-dir tests/test_arithmetic.py --no-panel --verbosity 1
orionis tests --start-dir tests --file-pattern "test_arithmetic.py" --method-pattern "testAdd*"
```

From the framework checkout root, `uv run orionis tests` discovers the public framework tests and runs them in a temporary application. In an application with its own registered `tests` command, use `orionis test` to select the built-in runner.

## Core concepts

### Application-aware cases

`TestCase` extends `unittest.IsolatedAsyncioTestCase`. At construction it wraps only the selected test method—not lifecycle hooks—and executes that method through `Application.invoke()`. This gives test methods the same automatic dependency resolution as application callables. Sync and async test methods are both accepted by the application invocation path.

Each case gets an isolated event loop. The slow-callback threshold is set to one second while asyncio debug behavior remains active. The method-name matcher is held in a `ContextVar`, so concurrent discovery contexts do not overwrite one another.

### Discovery and execution

`TestingEngine` walks the configured directory recursively, including directories without `__init__.py`, loads matching files, and filters individual methods. Relative paths use the discovery root, which defaults to the application's base path. Set `engine.setDiscoveryRoot(source_root)` when an isolated application runs tests stored in another source tree. An explicit Python file selects that module alone, without walking sibling directories or applying the file glob. Paths must exist inside the discovery root. Directory traversal errors propagate to the caller. A module already imported from another project is rejected to prevent executing the wrong tests.

The method glob applies to short method names, including custom prefixes such as `check*`. The engine installs its matcher only while constructing cases and restores the caller's matcher afterward, including after an import failure. It creates a fresh suite for every run and executes the synchronous `unittest` runner in a worker thread with the caller's context variables, keeping the caller's event loop available.

`orionis tests` returns 1 and prints an explicit diagnostic when discovery or filters produce no results. Empty execution is not a successful validation. Nonempty results still distinguish passed, failed, errored and skipped tests; skips are not counted as passes.

Discovery imports modules on the calling thread, before suite execution
moves to a worker. It is not a dry run: module-level code and import errors
are observable. Point discovery at a known public test directory; the core
CI script's private-directory exclusion is not a general engine filter.

## Common workflows

### Test resolved dependencies

Annotate the test method like any application-invoked callable. The import
must be available at runtime. For this example configure an isolated test
cache (such as memory); it writes and deletes a unique key:

```python
from uuid import uuid4
from orionis.cache.contracts.cache_manager import ICacheManager
from orionis.test import TestCase


class TestHealth(TestCase):
    async def testCache(self, cache: ICacheManager) -> None:
        key = f"tests:health:{uuid4().hex}"
        try:
            await cache.set(key, "ok", ttl=10)
            self.assertEqual(await cache.get(key), "ok")
        finally:
            await cache.delete(key)
```

## Configuration

The [stock configuration](../../../../config/testing.py) and the typed
`Testing` entity use these defaults. String paths/patterns must be nonblank,
flags boolean, and verbosity an allowed integer or `VerbosityMode`.

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `TESTING_VERBOSITY` | `2` | `0` silent, `1` compact, `2` detailed. |
| `TESTING_FAIL_FAST` | `False` | Stop after the first failure or error. |
| `TESTING_START_DIR` | `tests` | Discovery directory or explicit Python file. |
| `TESTING_FILE_PATTERN` | `test_*.py` | File glob. |
| `TESTING_METHOD_PATTERN` | `test*` | Method glob. |
| `TESTING_CACHE_RESULTS` | `False` | Persist structured results as JSON. |

CLI arguments override the corresponding configured values. `--no-panel` suppresses the Rich start and summary panels independently of per-test verbosity.

Use `--start-dir` (`-s`), `--file-pattern`, `--method-pattern`, `--verbosity`
(`-v`) and `--fail-fast` (`-f`, pass `1` or `0`). `--fail-fast=0` can override
a configured `True`. Caching is configured by `testing.cache_results`, not
a `--cache` flag. For quiet runner output use **both** `--verbosity 0` and
`--no-panel`; neither option suppresses output from the code under test.

## Integration with Orionis

`TestingProvider` binds `ITestingEngine` as a singleton and pins the `Test` facade at boot. The `orionis tests` command resolves that engine, applies command-line overrides, runs it, and derives the process status from the returned structured results.

For automated checks, distinguish Reactor's exit status from the
[engine's result list](results-and-reference.md). For protocol assertions
or subscription cleanup, see [testing MCP](mcp-testing.md).

## Isolate test state

Each case uses an isolated event loop; the application, its singletons, and external data may remain shared. The base does not promise database rollback, cache flushing, or a separate scope per method. Use temporary or memory stores, unique keys, and explicit cleanup. The cache example deletes its key in `finally`. To resolve a scoped service, enter `async with app.beginScope()` and resolve it inside that block; do not request it as an argument before the scope exists. The `setUp` and `asyncSetUp` hooks retain their unittest signatures and do not receive automatic injection.

## Evidence and next steps

[case.py](../../cases/case.py) · [engine.py](../../core/engine.py) · [test_example.py](../../../../tests/test_example.py)

[Return to the module index](README.md).
