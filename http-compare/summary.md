# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 5445.15 | 18.34 | 17.85 | 20.93 | 21.41 | 0 |
| orionis-asgi | asgi | 1 | ok | 13276.96 | 7.52 | 7.69 | 9.79 | 10.62 | 0 |
| fastapi | asgi | 1 | ok | 4879.49 | 20.47 | 19.86 | 23.18 | 23.41 | 0 |
| starlette | asgi | 1 | ok | 6301.06 | 15.85 | 15.25 | 18.00 | 18.83 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 13360.59 | 7.48 | 7.42 | 9.76 | 10.58 | 0 |
| litestar | asgi | 2 | ok | 9942.72 | 10.05 | 9.14 | 12.17 | 12.48 | 0 |
| fastapi | asgi | 2 | ok | 8796.80 | 11.35 | 10.39 | 13.65 | 14.08 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 23193.78 | 4.31 | 4.28 | 5.60 | 6.49 | 0 |
| starlette | asgi | 2 | ok | 11678.15 | 8.55 | 7.61 | 10.72 | 11.01 | 0 |
| orionis-asgi | asgi | 2 | ok | 24142.88 | 4.14 | 4.05 | 5.52 | 6.42 | 0 |
| litestar | asgi | 3 | ok | 11295.79 | 8.84 | 9.17 | 10.21 | 12.08 | 0 |
| orionis-asgi | asgi | 3 | ok | 31540.25 | 3.17 | 2.96 | 5.10 | 6.73 | 0 |
| fastapi | asgi | 3 | ok | 9960.76 | 10.03 | 10.14 | 11.81 | 13.99 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 33947.61 | 2.94 | 2.72 | 4.66 | 5.90 | 0 |
| starlette | asgi | 3 | ok | 13299.11 | 7.51 | 7.73 | 8.60 | 10.12 | 0 |
| orionis-asgi | asgi | 4 | ok | 31497.93 | 3.17 | 2.99 | 5.46 | 6.96 | 0 |
| fastapi | asgi | 4 | ok | 11134.72 | 8.97 | 9.95 | 16.51 | 17.56 | 0 |
| litestar | asgi | 4 | ok | 11290.98 | 8.85 | 8.78 | 11.45 | 13.05 | 0 |
| starlette | asgi | 4 | ok | 14946.90 | 6.68 | 7.00 | 11.18 | 14.18 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 32917.59 | 3.03 | 2.86 | 5.35 | 6.95 | 0 |
