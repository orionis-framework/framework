# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8194.30 | 12.19 | 11.98 | 12.81 | 13.23 | 0 |
| orionis-asgi | asgi | 1 | ok | 26065.32 | 3.83 | 3.72 | 4.65 | 5.05 | 0 |
| fastapi | asgi | 1 | ok | 7177.21 | 13.92 | 13.68 | 14.64 | 14.71 | 0 |
| starlette | asgi | 1 | ok | 9686.92 | 10.32 | 10.10 | 10.84 | 10.95 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 22560.52 | 4.43 | 4.61 | 5.04 | 5.31 | 0 |
| litestar | asgi | 2 | ok | 15380.04 | 6.50 | 6.40 | 7.77 | 7.91 | 0 |
| fastapi | asgi | 2 | ok | 13291.63 | 7.52 | 7.31 | 8.34 | 9.13 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 36593.25 | 2.73 | 2.69 | 3.54 | 4.05 | 0 |
| starlette | asgi | 2 | ok | 18264.15 | 5.47 | 5.31 | 6.22 | 6.39 | 0 |
| orionis-asgi | asgi | 2 | ok | 38230.10 | 2.61 | 2.59 | 3.40 | 3.86 | 0 |
| litestar | asgi | 3 | ok | 17343.83 | 5.76 | 6.15 | 6.92 | 8.26 | 0 |
| orionis-asgi | asgi | 3 | ok | 48228.35 | 2.07 | 2.01 | 3.08 | 3.77 | 0 |
| fastapi | asgi | 3 | ok | 15218.62 | 6.56 | 6.63 | 8.41 | 8.90 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50257.17 | 1.99 | 1.90 | 3.05 | 3.70 | 0 |
| starlette | asgi | 3 | ok | 20302.69 | 4.92 | 5.22 | 5.95 | 7.38 | 0 |
| orionis-asgi | asgi | 4 | ok | 44449.52 | 2.25 | 2.13 | 3.88 | 5.04 | 0 |
| fastapi | asgi | 4 | ok | 16151.61 | 6.19 | 6.92 | 10.15 | 11.89 | 0 |
| litestar | asgi | 4 | ok | 17683.35 | 5.65 | 6.50 | 8.94 | 9.99 | 0 |
| starlette | asgi | 4 | ok | 21450.68 | 4.66 | 4.81 | 7.52 | 8.53 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 46727.17 | 2.14 | 2.01 | 3.81 | 4.99 | 0 |
