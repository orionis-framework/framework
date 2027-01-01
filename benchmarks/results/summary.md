# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 4044.16 | 24.69 | 23.57 | 29.81 | 30.35 | 0 |
| orionis-asgi | asgi | 1 | ok | 10776.99 | 9.27 | 7.67 | 13.83 | 14.20 | 0 |
| fastapi | asgi | 1 | ok | 3638.12 | 27.44 | 26.11 | 32.15 | 32.58 | 0 |
| starlette | asgi | 1 | ok | 4838.32 | 20.64 | 19.99 | 25.76 | 26.10 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 9106.12 | 10.97 | 11.71 | 13.97 | 14.24 | 0 |
| litestar | asgi | 2 | ok | 7307.75 | 13.66 | 11.94 | 16.95 | 17.36 | 0 |
| fastapi | asgi | 2 | ok | 6618.14 | 15.09 | 13.40 | 18.87 | 19.30 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 15727.50 | 6.35 | 6.30 | 7.83 | 8.62 | 0 |
| starlette | asgi | 2 | ok | 8217.46 | 12.15 | 10.64 | 19.14 | 19.61 | 0 |
| orionis-asgi | asgi | 2 | ok | 16121.47 | 6.20 | 6.17 | 8.09 | 8.98 | 0 |
| litestar | asgi | 3 | ok | 7908.00 | 12.63 | 12.51 | 14.53 | 15.50 | 0 |
| orionis-asgi | asgi | 3 | ok | 21011.50 | 4.75 | 4.60 | 7.18 | 8.62 | 0 |
| fastapi | asgi | 3 | ok | 7130.74 | 14.00 | 14.21 | 15.72 | 18.43 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 21403.90 | 4.67 | 4.45 | 7.07 | 8.64 | 0 |
| starlette | asgi | 3 | ok | 9102.41 | 10.97 | 10.97 | 12.27 | 13.62 | 0 |
| orionis-asgi | asgi | 4 | ok | 21019.01 | 4.75 | 4.55 | 7.78 | 9.69 | 0 |
| fastapi | asgi | 4 | ok | 8054.76 | 12.39 | 12.66 | 18.47 | 20.89 | 0 |
| litestar | asgi | 4 | ok | 8954.06 | 11.15 | 10.90 | 16.78 | 19.78 | 0 |
| starlette | asgi | 4 | ok | 10430.89 | 9.57 | 9.20 | 15.12 | 18.56 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 21305.18 | 4.69 | 4.44 | 7.84 | 9.76 | 0 |
