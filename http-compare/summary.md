# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 4194.05 | 23.81 | 23.09 | 28.97 | 29.46 | 0 |
| orionis-asgi | asgi | 1 | ok | 10493.14 | 9.52 | 7.94 | 13.86 | 14.21 | 0 |
| fastapi | asgi | 1 | ok | 3833.30 | 26.05 | 25.39 | 31.76 | 32.10 | 0 |
| starlette | asgi | 1 | ok | 4853.88 | 20.57 | 19.56 | 25.47 | 25.71 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 8720.84 | 11.45 | 12.03 | 13.98 | 14.21 | 0 |
| litestar | asgi | 2 | ok | 7337.26 | 13.61 | 11.92 | 17.17 | 17.58 | 0 |
| fastapi | asgi | 2 | ok | 6689.31 | 14.92 | 13.85 | 19.53 | 19.79 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 15783.21 | 6.33 | 6.14 | 8.22 | 9.23 | 0 |
| starlette | asgi | 2 | ok | 8486.75 | 11.77 | 10.02 | 15.36 | 15.84 | 0 |
| orionis-asgi | asgi | 2 | ok | 16085.32 | 6.21 | 6.20 | 7.69 | 8.53 | 0 |
| litestar | asgi | 3 | ok | 8140.92 | 12.27 | 12.53 | 13.62 | 15.69 | 0 |
| orionis-asgi | asgi | 3 | ok | 21603.03 | 4.62 | 4.53 | 6.93 | 8.62 | 0 |
| fastapi | asgi | 3 | ok | 7345.76 | 13.59 | 13.95 | 14.91 | 16.86 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 21642.21 | 4.62 | 4.40 | 7.05 | 8.35 | 0 |
| starlette | asgi | 3 | ok | 9368.65 | 10.66 | 10.79 | 12.13 | 13.96 | 0 |
| orionis-asgi | asgi | 4 | ok | 21122.75 | 4.73 | 4.52 | 7.89 | 9.79 | 0 |
| fastapi | asgi | 4 | ok | 8340.85 | 11.97 | 11.63 | 18.67 | 23.17 | 0 |
| litestar | asgi | 4 | ok | 9188.23 | 10.87 | 10.45 | 17.21 | 21.37 | 0 |
| starlette | asgi | 4 | ok | 10665.13 | 9.36 | 8.57 | 17.01 | 19.95 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 21700.83 | 4.60 | 4.40 | 7.71 | 9.53 | 0 |
