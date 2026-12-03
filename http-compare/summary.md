# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8131.83 | 12.29 | 12.04 | 13.02 | 13.48 | 0 |
| orionis-asgi | asgi | 1 | ok | 26271.80 | 3.80 | 3.71 | 4.67 | 5.08 | 0 |
| fastapi | asgi | 1 | ok | 7224.27 | 13.83 | 13.59 | 14.59 | 14.73 | 0 |
| starlette | asgi | 1 | ok | 9731.56 | 10.27 | 10.11 | 10.80 | 10.90 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 22736.28 | 4.40 | 4.61 | 4.97 | 5.16 | 0 |
| litestar | asgi | 2 | ok | 15589.66 | 6.41 | 6.16 | 7.10 | 7.41 | 0 |
| fastapi | asgi | 2 | ok | 13785.31 | 7.25 | 7.03 | 7.98 | 8.21 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37563.36 | 2.66 | 2.62 | 3.39 | 3.87 | 0 |
| starlette | asgi | 2 | ok | 18412.06 | 5.43 | 5.20 | 6.07 | 6.23 | 0 |
| orionis-asgi | asgi | 2 | ok | 38769.53 | 2.58 | 2.55 | 3.18 | 3.64 | 0 |
| litestar | asgi | 3 | ok | 17275.65 | 5.78 | 6.03 | 7.22 | 8.28 | 0 |
| orionis-asgi | asgi | 3 | ok | 48357.57 | 2.07 | 1.99 | 3.08 | 3.76 | 0 |
| fastapi | asgi | 3 | ok | 15349.82 | 6.51 | 7.19 | 7.96 | 9.36 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50187.49 | 1.99 | 1.90 | 3.04 | 3.82 | 0 |
| starlette | asgi | 3 | ok | 20581.74 | 4.86 | 5.23 | 5.76 | 6.90 | 0 |
| orionis-asgi | asgi | 4 | ok | 45450.71 | 2.20 | 2.08 | 3.81 | 4.87 | 0 |
| fastapi | asgi | 4 | ok | 15961.43 | 6.26 | 7.01 | 8.98 | 10.78 | 0 |
| litestar | asgi | 4 | ok | 18024.92 | 5.54 | 6.23 | 10.22 | 10.94 | 0 |
| starlette | asgi | 4 | ok | 21462.30 | 4.65 | 4.68 | 6.99 | 7.96 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47022.41 | 2.12 | 2.00 | 3.80 | 5.05 | 0 |
