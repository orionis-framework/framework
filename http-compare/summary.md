# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8121.50 | 12.30 | 12.37 | 12.83 | 12.99 | 0 |
| orionis-asgi | asgi | 1 | ok | 26408.16 | 3.78 | 3.66 | 4.57 | 4.94 | 0 |
| fastapi | asgi | 1 | ok | 7200.52 | 13.88 | 13.63 | 14.54 | 14.75 | 0 |
| starlette | asgi | 1 | ok | 9789.15 | 10.21 | 10.10 | 10.79 | 10.96 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23151.72 | 4.32 | 4.52 | 4.95 | 5.10 | 0 |
| litestar | asgi | 2 | ok | 15660.68 | 6.38 | 6.15 | 7.09 | 8.11 | 0 |
| fastapi | asgi | 2 | ok | 13836.70 | 7.22 | 7.01 | 8.76 | 8.94 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37950.41 | 2.63 | 2.61 | 3.32 | 3.73 | 0 |
| starlette | asgi | 2 | ok | 18422.79 | 5.42 | 5.30 | 6.03 | 6.88 | 0 |
| orionis-asgi | asgi | 2 | ok | 38238.45 | 2.61 | 2.56 | 3.40 | 3.86 | 0 |
| litestar | asgi | 3 | ok | 17481.08 | 5.72 | 5.93 | 7.15 | 8.15 | 0 |
| orionis-asgi | asgi | 3 | ok | 47978.00 | 2.08 | 2.01 | 3.19 | 4.00 | 0 |
| fastapi | asgi | 3 | ok | 15449.30 | 6.47 | 6.80 | 7.92 | 8.80 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 49882.15 | 2.00 | 1.95 | 3.17 | 4.05 | 0 |
| starlette | asgi | 3 | ok | 20536.50 | 4.87 | 5.01 | 5.93 | 7.14 | 0 |
| orionis-asgi | asgi | 4 | ok | 45106.43 | 2.21 | 2.08 | 3.90 | 5.03 | 0 |
| fastapi | asgi | 4 | ok | 16091.61 | 6.21 | 6.54 | 9.98 | 10.76 | 0 |
| litestar | asgi | 4 | ok | 18182.46 | 5.50 | 6.19 | 7.26 | 9.42 | 0 |
| starlette | asgi | 4 | ok | 21288.81 | 4.69 | 5.10 | 7.01 | 7.88 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 46593.88 | 2.14 | 1.98 | 3.87 | 5.11 | 0 |
