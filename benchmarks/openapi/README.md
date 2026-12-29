# OpenAPI benchmark

Compare route compilation, cached lookups, OpenAPI generation and peak memory
for 10, 100 and 1,000 routes. The [runner](run.py) checks that fresh and
restored routes produce identical documents without invoking the handler.

Run from the checkout root on an idle machine.

```sh
uv run --no-sync python -B -m benchmarks.openapi.run
```

Each JSON line reports the route count, median compilation and generation
times in milliseconds, median lookup time in microseconds and peak traced
memory in KiB.
