# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 5629.42 | 17.74 | 17.18 | 20.68 | 21.01 | 0 |
| orionis-asgi | asgi | 1 | ok | 13677.71 | 7.31 | 6.71 | 9.98 | 10.54 | 0 |
| fastapi | asgi | 1 | ok | 4935.57 | 20.24 | 19.72 | 23.35 | 23.71 | 0 |
| starlette | asgi | 1 | ok | 6544.25 | 15.27 | 14.79 | 17.93 | 18.29 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 13461.01 | 7.42 | 7.33 | 9.90 | 10.17 | 0 |
| litestar | asgi | 2 | ok | 10225.43 | 9.77 | 9.28 | 13.95 | 14.23 | 0 |
| fastapi | asgi | 2 | ok | 9064.81 | 11.02 | 10.07 | 13.63 | 13.98 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 24245.90 | 4.12 | 4.05 | 5.30 | 6.01 | 0 |
| starlette | asgi | 2 | ok | 11963.74 | 8.35 | 7.59 | 10.60 | 11.01 | 0 |
| orionis-asgi | asgi | 2 | ok | 24642.36 | 4.05 | 4.00 | 5.48 | 6.09 | 0 |
| litestar | asgi | 3 | ok | 11687.71 | 8.55 | 8.58 | 9.99 | 11.92 | 0 |
| orionis-asgi | asgi | 3 | ok | 33522.67 | 2.98 | 2.84 | 4.58 | 5.71 | 0 |
| fastapi | asgi | 3 | ok | 10231.00 | 9.76 | 9.70 | 12.30 | 14.04 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 36634.73 | 2.73 | 2.62 | 4.22 | 5.18 | 0 |
| starlette | asgi | 3 | ok | 13892.95 | 7.19 | 7.45 | 8.23 | 9.81 | 0 |
| orionis-asgi | asgi | 4 | ok | 32836.05 | 3.04 | 2.91 | 5.20 | 6.71 | 0 |
| fastapi | asgi | 4 | ok | 11494.48 | 8.69 | 10.20 | 14.60 | 16.68 | 0 |
| litestar | asgi | 4 | ok | 13103.28 | 7.62 | 7.24 | 13.98 | 15.22 | 0 |
| starlette | asgi | 4 | ok | 15590.57 | 6.41 | 6.55 | 10.05 | 12.50 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 34212.66 | 2.92 | 2.76 | 5.06 | 6.46 | 0 |
