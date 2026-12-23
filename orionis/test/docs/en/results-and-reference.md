# Results, configuration, and reference

[Manual](README.md) · [Español](../es/results-and-reference.md)

## Public API

The stable root imports are:

- `TestCase`: base class for Orionis application tests.
- `McpTestClient`: request, stream, and tool-call client for an MCP server.
- `McpTestResponse`: decoded response with `assertOk()` and `assertTextContains()`.

Import the engine contract from `orionis.test.contracts.engine`
(`ITestingEngine`), its implementation from `orionis.test.core.engine`
(`TestingEngine`), or `Test` from `orionis.support.facades`. The provider
registers a singleton: `await Test.resolve()` returns that application's
configured engine. Its settings are mutable. Construct `TestingEngine(app)`
when a caller needs independent filters; do not reconfigure a shared engine
while another caller is using it.

| Engine operation | Behavior |
| --- | --- |
| `setDiscoveryRoot(root, *, exclude_dirs=())` | Use a separate source tree for imports and relative test paths. Excluded directories are skipped during a recursive walk and can still be selected explicitly. |
| `setStartDir(start_dir)`, `setFilePattern(file_pattern)`, `setMethodPattern(method_pattern)` | Set discovery path, filename glob and short method-name glob. |
| `setVerbosity(verbosity)`, `setFailFast(*, fail_fast)`, `withoutPanel()` | Set per-result detail, early stop and panel suppression. The configuration methods are synchronous and return the same engine. |
| `discover() -> unittest.TestSuite` | Import matching modules and return a fresh suite without executing the cases. A nonexistent start path raises `FileNotFoundError`; a path outside the discovery root or an explicit non-Python file raises `ValueError`. |
| `await run() -> list[TestResult]` | Rediscover, execute in a worker thread and optionally write the JSON report. Returns `[]` for empty discovery; discovery, runner and cache I/O errors can propagate. |

`TestCase.setMethodPattern(pattern)` sets the wrapping matcher in the current
context; it does not configure engine file discovery. Prefer the engine
setter or CLI option to select methods for a run.

### Three different results

- **Reactor command:** exit `1` for no results or any `FAILED`/`ERRORED`
  outcome, `0` for nonempty results with neither. An all-skipped run can
  exit `0`; check counts when CI requires execution.
- **Engine:** returns structured records, not an exit code. A recorded test
  failure is a result, not an exception thrown by `engine.run()`.
- **Native runner:** `TestRunner(verbosity=0, failfast=False, buffer=False,
  warnings=None, with_panel=True, **kwargs).run(suite)` is synchronous.
  Its default result processor supports `wasSuccessful()`, `testsRun` and
  `getTestResults()`. This runner does not bootstrap the application.
  Import `TestResultProcessor` from `orionis.test.executors.results`.

### Report fields

`TestResult` (`orionis.test.entities.result`) is a frozen, keyword-only
dataclass with four required fields: `id`, `name`, `status`, `execution_time`
(seconds). The processor uses Python object identity for `id`; use the
qualified `name` to identify a case across runs. `status` is a `TestStatus`
from `orionis.test.enums.status`; `toDict()` exports its uppercase string.
The optional fields default to `None` when constructing the entity:

| Fields | Contents |
| --- | --- |
| `class_name`, `method`, `module`, `file_path`, `doc_string` | Test metadata where available. |
| `exception`, `error_message`, `traceback` | Exception class name, message and list of formatted traceback strings. A normal skip reason is kept by `unittest`, not copied into `error_message`. |
| `line_no`, `source_code` | Matching test-file line and nearby `(line_number, text)` pairs when recoverable. The processor supplies an empty list when there are no source lines. |

Passing subtests do not produce separate records. An unsuccessful subtest
does, so exported totals can differ from `testsRun`. A frozen result does
not make nested diagnostic lists immutable. With caching enabled, each
report is a UTF-8 JSON **array** at
`app.path("storage_framework")/cache/testing/<epoch-seconds>-<uuid-hex>.json`.
It is a record of the run, not a cache for skipping tests; protect reports
that include local paths, tracebacks or source excerpts.

## Errors and edge cases

- Running an application-aware case without a booted application causes dependency resolution to fail.
- Lifecycle methods (`setUp`, `tearDown`, class and async variants) are never wrapped as test methods.
- Import failures found by the loader are preserved in the suite instead of being removed by method filtering.
- Class fixture errors and skips are recorded even before the first test starts; outcomes outside an active test have zero execution time. Error source locations follow the supplied traceback, including when the result is recorded after exception handling has finished.
- `McpTestResponse.assertOk()` fails for JSON-RPC errors and tool results with `isError=True`.
- `request()` is for finite MCP exchanges; use `stream()` for subscriptions or other open-ended responses.
- Unexpected successes are failures, while expected failures are exported as skipped results.
- A failing subtest is represented in exported results and honors fail-fast behavior.
- JSON result filenames combine a timestamp and a unique identifier; runs in the same second retain separate reports.
- Rich's emoji output needs a Unicode-capable terminal; on legacy Windows code pages, set `PYTHONUTF8=1`.

## Performance and concurrency

Discovery creates a fresh `TestLoader` and suite each time. Execution moves to the default thread executor with a copy of the caller's context variables, while each `TestCase` owns its asyncio loop. Each engine applies its own method pattern during discovery and restores the previous context afterward. Result processor state is instance-local, so runs do not share verbosity or result lists. The Python import cache remains process-wide: discovery rejects a test module imported from another application root instead of silently reusing it. Run projects with overlapping module names in separate processes.

MCP requests create independent application scopes and close stream bodies in `finally`. The compiled MCP server and in-memory event bus are retained by the client, so reuse one client when testing multiple operations against the same server while keeping each request scoped.

## Compatibility

The module targets Python 3.14+ and extends standard `unittest` protocols. Existing `unittest` assertions and decorators remain usable. Orionis method and file filters use shell-style glob semantics through `fnmatch`, not regular expressions. Rich is responsible only for presentation; `TestResult` objects remain the machine-readable result contract.

## Module structure

| Path | Responsibility |
| --- | --- |
| `cases/case.py` | Application-aware isolated async `TestCase`. |
| `clients/mcp.py` | In-process MCP client and response assertions. |
| `contracts/engine.py` | Testing-engine interface used by the container. |
| `core/engine.py` | Configuration, recursive discovery, execution, and JSON cache. |
| `entities/result.py` | Immutable structured `TestResult`. |
| `enums/status.py` | `PASSED`, `FAILED`, `ERRORED`, and `SKIPPED` statuses. |
| `executors/results.py` | `unittest.TestResult` adapter and Rich rendering. |
| `executors/runner.py` | Runner, start panel, and summary panel. |
| `provider.py` | Deferred service registration and `Test` facade pinning. |

## Examples

### Use the lower-level runner

```python
import unittest

from orionis.test.executors.runner import TestRunner


class PlainCase(unittest.TestCase):
    def testValue(self) -> None:
        self.assertTrue(True)


suite = unittest.defaultTestLoader.loadTestsFromTestCase(PlainCase)
result = TestRunner(verbosity=0, with_panel=False).run(suite)
assert result.wasSuccessful()
assert result.testsRun == 1
(record,) = result.getTestResults()
assert record.toDict()["status"] == "PASSED"
```

### Run a selected module programmatically

From application code (not a test in the suite being selected), pass the
booted app containing the [quick-start test](writing-and-running-tests.md):

```python
from orionis.test.core.engine import TestingEngine
from orionis.test.enums.status import TestStatus


async def check_arithmetic(app):
    engine = TestingEngine(app).setStartDir("tests/test_arithmetic.py")
    engine.setMethodPattern("testAdd*").setFailFast(fail_fast=True)
    records = await engine.withoutPanel().setVerbosity(0).run()
    assert len(records) == 1 and records[0].status == TestStatus.PASSED
    return records[0].toDict()
```

### Validate testing configuration

```python
from orionis.foundation.config.testing import Testing, VerbosityMode

config = Testing(
    verbosity=VerbosityMode.MINIMAL,
    fail_fast=True,
    start_dir="tests/unit",
    file_pattern="test_*.py",
    method_pattern="testCreate*",
    cache_results=False,
)

assert config.verbosity == 1
assert config.fail_fast is True
```

## Evidence and next steps

[result.py](../../entities/result.py) · [runner.py](../../executors/runner.py) · [results.py](../../executors/results.py)

[Return to the module index](README.md).
