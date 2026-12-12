# Application testing

[Module overview](../README.md) · [Español](../es/README.md) · [Agent index](../llms.txt)

1. [Writing and running tests](writing-and-running-tests.md): run a case with `orionis tests`, select methods and manage fixtures.
2. [Testing MCP in process](mcp-testing.md): send JSON-RPC requests, assert results and release subscriptions.
3. [Results and API reference](results-and-reference.md): engine signatures, native runner, status mapping and cached reports.

Requires Python 3.14+. Use a booted Orionis application for `TestCase`
methods. Standard `unittest` assertions, skips, subtests and expected failures
remain available. MCP examples also require an application container and a
server declaration. See [application lifecycle](../../../foundation/docs/en/README.md)
and [MCP](../../../mcp/docs/en/README.md).
