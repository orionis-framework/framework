# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8194.39 | 12.19 | 11.98 | 12.73 | 12.86 | 0 |
| orionis-asgi | asgi | 1 | ok | 26328.38 | 3.80 | 3.70 | 4.56 | 4.92 | 0 |
| fastapi | asgi | 1 | ok | 7310.22 | 13.67 | 13.46 | 14.51 | 14.59 | 0 |
| starlette | asgi | 1 | ok | 9883.11 | 10.11 | 10.05 | 10.72 | 10.82 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23027.74 | 4.34 | 4.57 | 4.96 | 5.12 | 0 |
| litestar | asgi | 2 | ok | 15587.69 | 6.41 | 5.59 | 8.45 | 8.59 | 0 |
| fastapi | asgi | 2 | ok | 13645.87 | 7.32 | 7.12 | 8.03 | 8.45 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 36663.40 | 2.73 | 2.70 | 3.43 | 3.94 | 0 |
| starlette | asgi | 2 | ok | 18288.43 | 5.46 | 5.23 | 6.12 | 6.36 | 0 |
| orionis-asgi | asgi | 2 | ok | 37972.06 | 2.63 | 2.60 | 3.33 | 3.80 | 0 |
| litestar | asgi | 3 | ok | 17211.29 | 5.81 | 6.42 | 6.96 | 8.29 | 0 |
| orionis-asgi | asgi | 3 | ok | 47863.67 | 2.09 | 2.04 | 3.10 | 3.78 | 0 |
| fastapi | asgi | 3 | ok | 15276.61 | 6.54 | 7.22 | 7.76 | 9.26 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50275.19 | 1.99 | 1.88 | 2.98 | 3.71 | 0 |
| starlette | asgi | 3 | ok | 20446.74 | 4.89 | 5.19 | 5.75 | 6.88 | 0 |
| orionis-asgi | asgi | 4 | ok | 45387.93 | 2.20 | 2.09 | 3.79 | 4.90 | 0 |
| fastapi | asgi | 4 | ok | 16121.87 | 6.20 | 6.73 | 9.27 | 11.42 | 0 |
| litestar | asgi | 4 | ok | 17234.75 | 5.80 | 6.57 | 8.52 | 9.45 | 0 |
| starlette | asgi | 4 | ok | 21572.39 | 4.63 | 5.13 | 6.97 | 7.93 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 46938.28 | 2.13 | 2.01 | 3.78 | 4.98 | 0 |
