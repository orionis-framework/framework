# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8156.94 | 12.25 | 12.38 | 12.74 | 14.01 | 0 |
| orionis-asgi | asgi | 1 | ok | 26485.29 | 3.77 | 3.68 | 4.52 | 4.85 | 0 |
| fastapi | asgi | 1 | ok | 7223.69 | 13.83 | 13.53 | 14.48 | 14.69 | 0 |
| starlette | asgi | 1 | ok | 9797.13 | 10.20 | 10.06 | 10.72 | 10.79 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23022.64 | 4.34 | 4.55 | 4.94 | 5.07 | 0 |
| litestar | asgi | 2 | ok | 15732.07 | 6.35 | 6.11 | 7.06 | 7.24 | 0 |
| fastapi | asgi | 2 | ok | 13882.21 | 7.20 | 6.98 | 7.98 | 8.09 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37983.84 | 2.63 | 2.60 | 3.33 | 3.73 | 0 |
| starlette | asgi | 2 | ok | 18459.03 | 5.41 | 5.22 | 6.04 | 7.81 | 0 |
| orionis-asgi | asgi | 2 | ok | 38252.21 | 2.61 | 2.56 | 3.50 | 3.98 | 0 |
| litestar | asgi | 3 | ok | 17562.87 | 5.69 | 5.87 | 7.31 | 8.52 | 0 |
| orionis-asgi | asgi | 3 | ok | 48877.34 | 2.04 | 2.00 | 3.02 | 3.73 | 0 |
| fastapi | asgi | 3 | ok | 15371.77 | 6.50 | 6.59 | 8.19 | 9.92 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50330.28 | 1.98 | 1.90 | 3.01 | 3.78 | 0 |
| starlette | asgi | 3 | ok | 20574.36 | 4.86 | 5.17 | 5.76 | 7.16 | 0 |
| orionis-asgi | asgi | 4 | ok | 45167.55 | 2.21 | 2.10 | 3.86 | 4.96 | 0 |
| fastapi | asgi | 4 | ok | 16176.90 | 6.18 | 5.95 | 8.68 | 10.38 | 0 |
| litestar | asgi | 4 | ok | 18086.80 | 5.52 | 5.84 | 10.32 | 10.53 | 0 |
| starlette | asgi | 4 | ok | 21353.96 | 4.68 | 5.12 | 6.80 | 7.76 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47241.60 | 2.11 | 2.01 | 3.70 | 4.87 | 0 |
