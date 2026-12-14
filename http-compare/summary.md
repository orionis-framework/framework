# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8206.71 | 12.18 | 12.00 | 12.89 | 13.00 | 0 |
| orionis-asgi | asgi | 1 | ok | 26394.36 | 3.79 | 3.67 | 4.62 | 4.98 | 0 |
| fastapi | asgi | 1 | ok | 7263.40 | 13.76 | 13.53 | 14.52 | 14.64 | 0 |
| starlette | asgi | 1 | ok | 9786.79 | 10.21 | 10.06 | 10.76 | 10.86 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 22859.12 | 4.37 | 4.61 | 5.00 | 5.14 | 0 |
| litestar | asgi | 2 | ok | 15620.56 | 6.40 | 6.23 | 7.12 | 8.06 | 0 |
| fastapi | asgi | 2 | ok | 13557.61 | 7.37 | 7.31 | 8.13 | 8.65 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 36772.87 | 2.72 | 2.69 | 3.46 | 3.90 | 0 |
| starlette | asgi | 2 | ok | 18140.46 | 5.51 | 5.34 | 6.12 | 6.26 | 0 |
| orionis-asgi | asgi | 2 | ok | 37520.21 | 2.66 | 2.63 | 3.36 | 3.88 | 0 |
| litestar | asgi | 3 | ok | 17076.80 | 5.85 | 6.09 | 7.20 | 8.55 | 0 |
| orionis-asgi | asgi | 3 | ok | 47854.18 | 2.09 | 2.00 | 3.08 | 3.81 | 0 |
| fastapi | asgi | 3 | ok | 15184.80 | 6.58 | 7.09 | 7.72 | 9.37 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50051.77 | 2.00 | 1.94 | 2.99 | 3.77 | 0 |
| starlette | asgi | 3 | ok | 20531.88 | 4.87 | 5.18 | 5.82 | 7.02 | 0 |
| orionis-asgi | asgi | 4 | ok | 45001.62 | 2.22 | 2.11 | 3.87 | 5.02 | 0 |
| fastapi | asgi | 4 | ok | 15893.31 | 6.29 | 7.56 | 9.33 | 10.30 | 0 |
| litestar | asgi | 4 | ok | 17471.23 | 5.72 | 5.87 | 8.43 | 10.01 | 0 |
| starlette | asgi | 4 | ok | 20302.10 | 4.92 | 5.11 | 6.94 | 7.98 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 46308.32 | 2.16 | 2.04 | 3.82 | 4.98 | 0 |
