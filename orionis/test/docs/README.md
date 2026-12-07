# Application testing

`orionis.test` runs application-aware tests using Python's `unittest`.
Run cases through Reactor when they need Orionis: the selected test method,
even a synchronous one, is invoked through the booted application container.
An isolated event loop does not isolate a database, cache or singleton.

The testing engine imports matching modules, builds a fresh suite and
runs it in a worker thread. The result processor records outcomes and
diagnostics; Reactor turns them into a command exit status. For MCP,
an in-process client exercises the real JSON-RPC dispatcher without a server
process or network transport.

| Task | Guide |
| --- | --- |
| Write a case, inject services, select files or configure the CLI | [Writing and running tests](en/writing-and-running-tests.md) |
| Test MCP requests, tools, notifications and streams | [MCP testing](en/mcp-testing.md) |
| Run a suite programmatically, interpret statuses or inspect JSON reports | [Results and API reference](en/results-and-reference.md) |

[English manual](en/README.md) · [Manual en español](README.es.md) · [Agent index](llms.txt)
