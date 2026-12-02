# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 6729.82 | 14.84 | 14.21 | 18.32 | 18.76 | 0 |
| orionis-asgi | asgi | 1 | ok | 17495.18 | 5.71 | 4.74 | 8.88 | 9.22 | 0 |
| fastapi | asgi | 1 | ok | 6266.04 | 15.94 | 15.39 | 19.38 | 20.00 | 0 |
| starlette | asgi | 1 | ok | 9191.30 | 10.87 | 10.51 | 14.00 | 14.55 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 14951.40 | 6.68 | 7.54 | 8.35 | 8.57 | 0 |
| litestar | asgi | 2 | ok | 11930.66 | 8.37 | 8.27 | 13.26 | 13.79 | 0 |
| fastapi | asgi | 2 | ok | 10751.24 | 9.29 | 8.17 | 12.17 | 12.50 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 23327.17 | 4.28 | 4.42 | 5.58 | 5.96 | 0 |
| starlette | asgi | 2 | ok | 15257.92 | 6.55 | 6.25 | 11.58 | 12.09 | 0 |
| orionis-asgi | asgi | 2 | ok | 23932.40 | 4.17 | 4.14 | 5.90 | 6.37 | 0 |
| litestar | asgi | 3 | ok | 11691.75 | 8.54 | 8.62 | 10.61 | 11.86 | 0 |
| orionis-asgi | asgi | 3 | ok | 32189.77 | 3.10 | 2.93 | 4.99 | 6.14 | 0 |
| fastapi | asgi | 3 | ok | 11045.12 | 9.04 | 9.55 | 10.82 | 11.76 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 34293.09 | 2.91 | 2.74 | 4.73 | 6.00 | 0 |
| starlette | asgi | 3 | ok | 14595.13 | 6.84 | 7.34 | 8.01 | 9.66 | 0 |
| orionis-asgi | asgi | 4 | ok | 32389.28 | 3.08 | 2.93 | 5.21 | 6.65 | 0 |
| fastapi | asgi | 4 | ok | 11671.72 | 8.56 | 8.31 | 15.40 | 19.31 | 0 |
| litestar | asgi | 4 | ok | 12924.50 | 7.73 | 7.79 | 12.68 | 14.46 | 0 |
| starlette | asgi | 4 | ok | 15724.60 | 6.35 | 6.28 | 10.06 | 11.77 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 33254.13 | 3.00 | 2.85 | 5.16 | 6.62 | 0 |
