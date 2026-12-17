# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8233.03 | 12.14 | 11.88 | 12.69 | 14.17 | 0 |
| orionis-asgi | asgi | 1 | ok | 26934.88 | 3.71 | 3.59 | 4.55 | 4.93 | 0 |
| fastapi | asgi | 1 | ok | 7216.61 | 13.84 | 13.60 | 14.53 | 14.69 | 0 |
| starlette | asgi | 1 | ok | 9796.05 | 10.20 | 10.05 | 10.75 | 10.84 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23052.95 | 4.34 | 4.51 | 4.97 | 5.15 | 0 |
| litestar | asgi | 2 | ok | 15596.06 | 6.41 | 6.19 | 7.16 | 7.26 | 0 |
| fastapi | asgi | 2 | ok | 13682.40 | 7.30 | 7.12 | 8.06 | 8.20 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37842.63 | 2.64 | 2.60 | 3.41 | 3.89 | 0 |
| starlette | asgi | 2 | ok | 18538.96 | 5.39 | 5.18 | 6.00 | 6.14 | 0 |
| orionis-asgi | asgi | 2 | ok | 38801.37 | 2.58 | 2.54 | 3.22 | 3.71 | 0 |
| litestar | asgi | 3 | ok | 17437.81 | 5.73 | 5.78 | 7.04 | 8.22 | 0 |
| orionis-asgi | asgi | 3 | ok | 48563.31 | 2.06 | 1.98 | 3.03 | 3.74 | 0 |
| fastapi | asgi | 3 | ok | 15462.87 | 6.46 | 6.61 | 8.69 | 9.88 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50492.67 | 1.98 | 1.89 | 3.02 | 3.81 | 0 |
| starlette | asgi | 3 | ok | 20743.79 | 4.82 | 5.00 | 5.72 | 6.72 | 0 |
| orionis-asgi | asgi | 4 | ok | 45389.68 | 2.20 | 2.10 | 3.75 | 4.86 | 0 |
| fastapi | asgi | 4 | ok | 15984.66 | 6.25 | 6.96 | 10.00 | 11.73 | 0 |
| litestar | asgi | 4 | ok | 18336.23 | 5.45 | 5.41 | 9.69 | 10.12 | 0 |
| starlette | asgi | 4 | ok | 20661.18 | 4.84 | 5.15 | 6.91 | 7.73 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47397.83 | 2.11 | 2.01 | 3.70 | 4.92 | 0 |
