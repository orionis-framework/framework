# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8250.25 | 12.11 | 11.91 | 12.78 | 13.18 | 0 |
| orionis-asgi | asgi | 1 | ok | 26738.15 | 3.74 | 3.63 | 4.53 | 4.89 | 0 |
| fastapi | asgi | 1 | ok | 7278.19 | 13.73 | 13.61 | 14.64 | 14.76 | 0 |
| starlette | asgi | 1 | ok | 9860.91 | 10.13 | 10.00 | 10.78 | 10.87 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 22923.29 | 4.36 | 4.57 | 4.97 | 5.18 | 0 |
| litestar | asgi | 2 | ok | 15365.06 | 6.50 | 6.32 | 7.19 | 7.33 | 0 |
| fastapi | asgi | 2 | ok | 13515.57 | 7.39 | 7.46 | 8.79 | 8.95 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37291.83 | 2.68 | 2.63 | 3.52 | 4.03 | 0 |
| starlette | asgi | 2 | ok | 18501.77 | 5.40 | 5.18 | 6.03 | 6.17 | 0 |
| orionis-asgi | asgi | 2 | ok | 38545.59 | 2.59 | 2.57 | 3.27 | 3.77 | 0 |
| litestar | asgi | 3 | ok | 17225.80 | 5.80 | 6.05 | 7.03 | 8.22 | 0 |
| orionis-asgi | asgi | 3 | ok | 48602.70 | 2.06 | 1.97 | 3.06 | 3.76 | 0 |
| fastapi | asgi | 3 | ok | 15237.70 | 6.56 | 6.82 | 7.85 | 9.83 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50018.53 | 2.00 | 1.91 | 3.11 | 3.97 | 0 |
| starlette | asgi | 3 | ok | 20395.33 | 4.90 | 5.20 | 5.94 | 7.01 | 0 |
| orionis-asgi | asgi | 4 | ok | 45153.35 | 2.21 | 2.10 | 3.78 | 4.86 | 0 |
| fastapi | asgi | 4 | ok | 15423.72 | 6.48 | 7.18 | 9.46 | 10.44 | 0 |
| litestar | asgi | 4 | ok | 17975.59 | 5.56 | 5.77 | 8.78 | 10.11 | 0 |
| starlette | asgi | 4 | ok | 20636.09 | 4.84 | 5.04 | 5.89 | 7.14 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47263.73 | 2.11 | 1.98 | 3.75 | 4.92 | 0 |
