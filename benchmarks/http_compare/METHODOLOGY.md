# HTTP benchmark methodology

The [comparison](README.md) covers routing and plain-text responses. Each
configuration runs in a separate process on the same machine. The
[Orionis API route](apps/orionis/routes/api.py) serves both interfaces. The runner
stages that route in an isolated working directory before starting Granian.

## Server configuration

Exact versions are pinned in the `benchmark` group of
[`pyproject.toml`](../../pyproject.toml) and resolved in `uv.lock`.
The runner validates the selected servers against those same versions.

Each configuration runs with **1, 2, 3, and 4 workers**, HTTP/1.1 keep-alive,
and the `asyncio` event loop.

Each server binds an ephemeral port on loopback. The runner identifies its
own listening socket and checks that the requested workers have started.

On Linux, the Uvicorn launcher enables `TCP_NODELAY` on the TCP socket before
sharing it between workers. This preserves the policy used by `asyncio` with
one worker and avoids Nagle and delayed ACK latency for small responses.
Handlers, the `h11` protocol, and load settings remain unchanged. The setting
is recorded as `uvicorn_multi_worker_tcp_nodelay` in `diagnostics.json`.

## Preparation and measurement

Orionis ASGI and RSGI receive two HTTP probes on a persistent connection
and a separate two-second warm-up by default. FastAPI, Litestar and Starlette
receive a TCP connectivity check with no HTTP traffic before measurement.
Their first measured requests can include first-request initialization costs.
This setup compares the selected configurations with different startup
conditions. It does not establish equivalent cold-start or steady-state costs.

Only the measured runs contribute to the charts and summary. The raw files,
`commands.json` and `diagnostics.json` record the execution order, preparation
and measurements for each configuration.

## Run locally

From the repository root with Python 3.14.8 available, run the following.

```sh
uv sync --locked --group benchmark --no-default-groups --python 3.14.8
uv run --no-sync python -B -m benchmarks.http_compare.run
```

The full comparison runs on Ubuntu 24.04 with Python 3.14.8.
On Windows, use `--workers 1`. Select cases with `--frameworks` and inspect
available options with `--help`.
Each run requires a new or empty output directory.

## Results

The [main README charts](../../README.md#http-benchmarks) show HTTP 200 requests
per second for each worker count. The [published reports][reports] include
throughput, mean latency, p50, p95, p99, status, and errors.

The daily run uses 100 concurrent connections and the median of three
10-second measurements per configuration.
Latencies are expressed in milliseconds, and worker counts are kept separate.

Local runs write to `benchmark-results/http-compare/` by default.
The eight published files live in [`benchmarks/results/` on `1.x`][reports].

| File | Contents |
| --- | --- |
| `summary.md` | Results table. |
| `summary.csv` | Results for spreadsheets. |
| `summary.json` | Structured results by framework and worker count. |
| `environment.json` | Measured commit, tool versions and runner details. |
| `throughput-N-workers.svg` | Throughput chart for each worker count. |

Failed cases are explicitly labeled and do not publish metrics.
Technical details are retained separately in `diagnostics.json`.
Configuration errors and execution exceptions also appear on stderr, including
the GitHub Actions log. Charts are generated only when the entire comparison
finishes without errors.

GitHub Actions schedules the comparison daily at 21:37 UTC (16:37 in Bogotá).
For a manual run, choose **Actions → HTTP Framework Comparison → Run workflow**
on `master`. The workflow checks out `1.x` and records its commit in
`environment.json`. A separate job publishes the charts and reports only
if that commit is still the tip of `1.x`. The run retains its raw measurements
and logs as an artifact for 30 days.

[reports]:
    https://github.com/orionis-framework/framework/tree/1.x/benchmarks/results
