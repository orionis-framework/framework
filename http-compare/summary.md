# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8180.84 | 12.21 | 11.98 | 12.83 | 12.92 | 0 |
| orionis-asgi | asgi | 1 | ok | 26013.87 | 3.84 | 3.75 | 4.68 | 5.05 | 0 |
| fastapi | asgi | 1 | ok | 7340.97 | 13.61 | 13.48 | 14.48 | 14.64 | 0 |
| starlette | asgi | 1 | ok | 9883.89 | 10.11 | 10.00 | 10.74 | 10.85 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23122.11 | 4.32 | 4.51 | 4.94 | 5.09 | 0 |
| litestar | asgi | 2 | ok | 15695.90 | 6.37 | 6.66 | 7.87 | 7.98 | 0 |
| fastapi | asgi | 2 | ok | 13833.66 | 7.22 | 7.02 | 8.00 | 9.38 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37473.18 | 2.67 | 2.63 | 3.43 | 3.97 | 0 |
| starlette | asgi | 2 | ok | 18442.75 | 5.42 | 5.23 | 6.15 | 6.31 | 0 |
| orionis-asgi | asgi | 2 | ok | 38919.41 | 2.57 | 2.54 | 3.19 | 3.68 | 0 |
| litestar | asgi | 3 | ok | 17379.87 | 5.75 | 5.95 | 7.16 | 8.17 | 0 |
| orionis-asgi | asgi | 3 | ok | 48826.03 | 2.05 | 1.97 | 3.03 | 3.72 | 0 |
| fastapi | asgi | 3 | ok | 15324.96 | 6.52 | 6.60 | 7.95 | 8.52 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50122.06 | 1.99 | 1.89 | 3.01 | 3.78 | 0 |
| starlette | asgi | 3 | ok | 20682.97 | 4.83 | 5.17 | 5.70 | 6.86 | 0 |
| orionis-asgi | asgi | 4 | ok | 45479.75 | 2.20 | 2.10 | 3.74 | 4.83 | 0 |
| fastapi | asgi | 4 | ok | 16089.57 | 6.21 | 7.25 | 9.21 | 11.10 | 0 |
| litestar | asgi | 4 | ok | 18112.53 | 5.52 | 5.93 | 8.58 | 9.88 | 0 |
| starlette | asgi | 4 | ok | 21640.56 | 4.62 | 5.18 | 7.99 | 9.28 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47375.13 | 2.11 | 1.98 | 3.75 | 4.97 | 0 |
