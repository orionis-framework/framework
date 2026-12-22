# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 4214.11 | 23.70 | 22.76 | 28.99 | 29.57 | 0 |
| orionis-asgi | asgi | 1 | ok | 10693.32 | 9.34 | 7.89 | 13.56 | 13.86 | 0 |
| fastapi | asgi | 1 | ok | 3887.58 | 25.69 | 25.22 | 30.87 | 31.85 | 0 |
| starlette | asgi | 1 | ok | 4848.19 | 20.60 | 19.67 | 25.62 | 25.91 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 9382.06 | 10.64 | 11.41 | 13.20 | 13.48 | 0 |
| litestar | asgi | 2 | ok | 7266.80 | 13.74 | 12.00 | 17.38 | 17.74 | 0 |
| fastapi | asgi | 2 | ok | 6689.65 | 14.93 | 15.58 | 22.47 | 22.96 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 16133.70 | 6.19 | 6.18 | 7.72 | 8.42 | 0 |
| starlette | asgi | 2 | ok | 8448.19 | 11.82 | 9.91 | 15.58 | 16.06 | 0 |
| orionis-asgi | asgi | 2 | ok | 16287.68 | 6.13 | 6.10 | 7.89 | 8.71 | 0 |
| litestar | asgi | 3 | ok | 8120.30 | 12.30 | 12.05 | 14.65 | 15.77 | 0 |
| orionis-asgi | asgi | 3 | ok | 21480.32 | 4.65 | 4.51 | 7.17 | 8.82 | 0 |
| fastapi | asgi | 3 | ok | 7275.41 | 13.73 | 13.97 | 15.31 | 17.23 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 21955.59 | 4.55 | 4.30 | 6.94 | 8.53 | 0 |
| starlette | asgi | 3 | ok | 9406.18 | 10.62 | 10.60 | 11.54 | 13.64 | 0 |
| orionis-asgi | asgi | 4 | ok | 21142.98 | 4.72 | 4.54 | 7.72 | 9.54 | 0 |
| fastapi | asgi | 4 | ok | 8311.68 | 12.01 | 11.41 | 18.14 | 20.29 | 0 |
| litestar | asgi | 4 | ok | 9245.05 | 10.80 | 9.79 | 16.93 | 21.48 | 0 |
| starlette | asgi | 4 | ok | 10665.72 | 9.36 | 9.52 | 14.91 | 17.99 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 21943.71 | 4.55 | 4.32 | 7.58 | 9.42 | 0 |
