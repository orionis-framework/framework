# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 7358.78 | 13.58 | 12.93 | 17.00 | 17.21 | 0 |
| orionis-asgi | asgi | 1 | ok | 18843.73 | 5.30 | 4.37 | 8.34 | 8.55 | 0 |
| fastapi | asgi | 1 | ok | 6516.39 | 15.33 | 14.84 | 18.68 | 18.94 | 0 |
| starlette | asgi | 1 | ok | 9538.52 | 10.48 | 10.11 | 14.00 | 14.22 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 18325.53 | 5.45 | 4.77 | 7.87 | 8.03 | 0 |
| litestar | asgi | 2 | ok | 12864.14 | 7.76 | 6.49 | 10.38 | 10.70 | 0 |
| fastapi | asgi | 2 | ok | 11359.01 | 8.79 | 7.55 | 11.20 | 11.48 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 23963.87 | 4.17 | 4.39 | 5.23 | 5.79 | 0 |
| starlette | asgi | 2 | ok | 15683.33 | 6.37 | 5.18 | 8.82 | 9.38 | 0 |
| orionis-asgi | asgi | 2 | ok | 25089.59 | 3.98 | 3.89 | 5.20 | 5.67 | 0 |
| litestar | asgi | 3 | ok | 12429.33 | 8.04 | 8.05 | 9.79 | 10.52 | 0 |
| orionis-asgi | asgi | 3 | ok | 33558.21 | 2.98 | 2.82 | 4.89 | 6.06 | 0 |
| fastapi | asgi | 3 | ok | 11202.04 | 8.92 | 9.44 | 10.78 | 12.05 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 34504.55 | 2.90 | 2.73 | 4.76 | 6.04 | 0 |
| starlette | asgi | 3 | ok | 14715.98 | 6.79 | 7.03 | 7.92 | 9.44 | 0 |
| orionis-asgi | asgi | 4 | ok | 32528.33 | 3.07 | 2.92 | 5.20 | 6.64 | 0 |
| fastapi | asgi | 4 | ok | 11908.37 | 8.39 | 8.14 | 13.64 | 16.88 | 0 |
| litestar | asgi | 4 | ok | 13153.85 | 7.59 | 8.01 | 12.68 | 15.86 | 0 |
| starlette | asgi | 4 | ok | 15960.36 | 6.26 | 6.45 | 9.92 | 11.09 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 33377.15 | 2.99 | 2.81 | 5.18 | 6.58 | 0 |
