# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 5661.51 | 17.64 | 16.92 | 21.97 | 22.93 | 0 |
| orionis-asgi | asgi | 1 | ok | 15246.04 | 6.55 | 5.39 | 10.74 | 11.19 | 0 |
| fastapi | asgi | 1 | ok | 4828.09 | 20.68 | 20.26 | 24.66 | 26.20 | 0 |
| starlette | asgi | 1 | ok | 7232.77 | 13.81 | 13.26 | 18.31 | 18.58 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 13130.42 | 7.61 | 7.45 | 10.14 | 10.36 | 0 |
| litestar | asgi | 2 | ok | 9769.32 | 10.22 | 8.63 | 13.48 | 13.91 | 0 |
| fastapi | asgi | 2 | ok | 8581.36 | 11.64 | 10.04 | 15.03 | 17.13 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 18996.56 | 5.26 | 5.29 | 6.78 | 7.17 | 0 |
| starlette | asgi | 2 | ok | 11880.73 | 8.41 | 6.83 | 12.14 | 12.37 | 0 |
| orionis-asgi | asgi | 2 | ok | 19810.03 | 5.04 | 4.98 | 6.71 | 7.49 | 0 |
| litestar | asgi | 3 | ok | 9444.46 | 10.58 | 10.86 | 12.78 | 14.00 | 0 |
| orionis-asgi | asgi | 3 | ok | 25337.88 | 3.94 | 3.69 | 6.45 | 8.08 | 0 |
| fastapi | asgi | 3 | ok | 8642.43 | 11.56 | 12.20 | 13.53 | 15.10 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 25366.75 | 3.94 | 3.65 | 6.66 | 8.52 | 0 |
| starlette | asgi | 3 | ok | 11269.38 | 8.86 | 9.22 | 10.56 | 12.85 | 0 |
| orionis-asgi | asgi | 4 | ok | 24469.79 | 4.08 | 3.88 | 6.91 | 8.74 | 0 |
| fastapi | asgi | 4 | ok | 9154.97 | 10.91 | 10.64 | 16.60 | 21.14 | 0 |
| litestar | asgi | 4 | ok | 10120.68 | 9.87 | 9.40 | 16.68 | 21.04 | 0 |
| starlette | asgi | 4 | ok | 11857.17 | 8.42 | 8.56 | 13.10 | 15.78 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 25757.60 | 3.88 | 3.69 | 6.55 | 8.31 | 0 |
