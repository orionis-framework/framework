# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8197.67 | 12.19 | 11.98 | 12.89 | 12.99 | 0 |
| orionis-asgi | asgi | 1 | ok | 26820.63 | 3.73 | 3.63 | 4.52 | 4.93 | 0 |
| fastapi | asgi | 1 | ok | 7306.09 | 13.68 | 13.49 | 14.53 | 14.62 | 0 |
| starlette | asgi | 1 | ok | 9741.64 | 10.26 | 10.15 | 10.81 | 10.90 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 22989.44 | 4.35 | 4.56 | 4.94 | 5.09 | 0 |
| litestar | asgi | 2 | ok | 15559.68 | 6.42 | 6.18 | 7.12 | 7.51 | 0 |
| fastapi | asgi | 2 | ok | 13710.19 | 7.29 | 7.02 | 8.09 | 9.37 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37860.52 | 2.64 | 2.61 | 3.46 | 4.02 | 0 |
| starlette | asgi | 2 | ok | 18336.01 | 5.45 | 5.21 | 6.77 | 6.92 | 0 |
| orionis-asgi | asgi | 2 | ok | 38882.22 | 2.57 | 2.55 | 3.32 | 3.82 | 0 |
| litestar | asgi | 3 | ok | 17336.96 | 5.76 | 5.87 | 7.31 | 8.30 | 0 |
| orionis-asgi | asgi | 3 | ok | 48985.46 | 2.04 | 1.99 | 3.06 | 3.78 | 0 |
| fastapi | asgi | 3 | ok | 15324.64 | 6.52 | 7.07 | 7.89 | 8.58 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50082.02 | 1.99 | 1.93 | 3.07 | 3.83 | 0 |
| starlette | asgi | 3 | ok | 20502.54 | 4.87 | 5.07 | 5.90 | 7.39 | 0 |
| orionis-asgi | asgi | 4 | ok | 45686.23 | 2.19 | 2.07 | 3.82 | 5.03 | 0 |
| fastapi | asgi | 4 | ok | 16137.38 | 6.19 | 6.63 | 10.51 | 10.83 | 0 |
| litestar | asgi | 4 | ok | 17457.24 | 5.72 | 5.97 | 6.84 | 9.16 | 0 |
| starlette | asgi | 4 | ok | 20761.34 | 4.81 | 4.77 | 6.17 | 7.20 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47476.33 | 2.10 | 1.98 | 3.75 | 4.93 | 0 |
