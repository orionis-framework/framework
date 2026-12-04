# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8243.02 | 12.12 | 11.89 | 12.72 | 12.94 | 0 |
| orionis-asgi | asgi | 1 | ok | 26820.89 | 3.73 | 3.63 | 4.51 | 4.90 | 0 |
| fastapi | asgi | 1 | ok | 7239.82 | 13.80 | 13.51 | 14.44 | 14.52 | 0 |
| starlette | asgi | 1 | ok | 9914.97 | 10.08 | 9.98 | 10.69 | 10.78 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23346.49 | 4.28 | 4.47 | 4.91 | 5.08 | 0 |
| litestar | asgi | 2 | ok | 15774.51 | 6.33 | 6.83 | 7.87 | 8.13 | 0 |
| fastapi | asgi | 2 | ok | 13815.20 | 7.23 | 7.01 | 8.23 | 8.62 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37546.82 | 2.66 | 2.63 | 3.44 | 3.92 | 0 |
| starlette | asgi | 2 | ok | 18492.11 | 5.40 | 5.20 | 6.33 | 6.45 | 0 |
| orionis-asgi | asgi | 2 | ok | 38371.80 | 2.60 | 2.56 | 3.37 | 3.87 | 0 |
| litestar | asgi | 3 | ok | 17494.70 | 5.71 | 5.81 | 7.03 | 8.77 | 0 |
| orionis-asgi | asgi | 3 | ok | 47983.37 | 2.08 | 2.01 | 3.17 | 3.87 | 0 |
| fastapi | asgi | 3 | ok | 15379.19 | 6.50 | 6.80 | 7.80 | 8.82 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 49926.06 | 2.00 | 1.91 | 3.04 | 3.89 | 0 |
| starlette | asgi | 3 | ok | 20724.21 | 4.82 | 5.00 | 5.70 | 7.26 | 0 |
| orionis-asgi | asgi | 4 | ok | 45336.93 | 2.20 | 2.08 | 3.82 | 4.88 | 0 |
| fastapi | asgi | 4 | ok | 16162.10 | 6.18 | 7.19 | 9.10 | 11.37 | 0 |
| litestar | asgi | 4 | ok | 18061.48 | 5.53 | 6.29 | 9.07 | 10.58 | 0 |
| starlette | asgi | 4 | ok | 21631.97 | 4.62 | 4.95 | 6.63 | 7.61 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47044.82 | 2.12 | 1.99 | 3.80 | 4.95 | 0 |
