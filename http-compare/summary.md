# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 9981.07 | 10.01 | 9.57 | 11.45 | 12.56 | 0 |
| orionis-asgi | asgi | 1 | ok | 27239.74 | 3.67 | 3.84 | 4.63 | 5.02 | 0 |
| fastapi | asgi | 1 | ok | 8779.60 | 11.38 | 10.98 | 13.07 | 14.20 | 0 |
| starlette | asgi | 1 | ok | 12053.76 | 8.29 | 8.02 | 9.54 | 10.28 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 25454.15 | 3.93 | 3.88 | 4.52 | 4.92 | 0 |
| litestar | asgi | 2 | ok | 18224.38 | 5.48 | 5.07 | 6.82 | 7.18 | 0 |
| fastapi | asgi | 2 | ok | 15557.65 | 6.42 | 6.11 | 7.67 | 8.46 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 39732.72 | 2.51 | 2.48 | 3.21 | 3.95 | 0 |
| starlette | asgi | 2 | ok | 21009.67 | 4.76 | 4.39 | 5.78 | 6.20 | 0 |
| orionis-asgi | asgi | 2 | ok | 40151.65 | 2.49 | 2.49 | 3.34 | 4.24 | 0 |
| litestar | asgi | 3 | ok | 19099.68 | 5.23 | 5.27 | 7.38 | 8.28 | 0 |
| orionis-asgi | asgi | 3 | ok | 49592.31 | 2.01 | 1.91 | 3.33 | 4.21 | 0 |
| fastapi | asgi | 3 | ok | 16740.36 | 5.97 | 5.72 | 7.98 | 8.81 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50998.70 | 1.96 | 1.87 | 3.18 | 4.13 | 0 |
| starlette | asgi | 3 | ok | 22789.72 | 4.38 | 4.53 | 6.21 | 6.92 | 0 |
| orionis-asgi | asgi | 4 | ok | 49204.28 | 2.03 | 1.91 | 3.60 | 4.73 | 0 |
| fastapi | asgi | 4 | ok | 18533.08 | 5.39 | 5.64 | 8.99 | 10.24 | 0 |
| litestar | asgi | 4 | ok | 21430.09 | 4.66 | 5.00 | 7.64 | 8.88 | 0 |
| starlette | asgi | 4 | ok | 25240.28 | 3.96 | 4.08 | 6.03 | 7.01 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 49203.06 | 2.03 | 1.91 | 3.56 | 4.70 | 0 |
