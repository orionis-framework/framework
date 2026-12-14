# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 5619.19 | 17.78 | 16.72 | 21.89 | 23.20 | 0 |
| orionis-asgi | asgi | 1 | ok | 14704.98 | 6.79 | 5.58 | 10.81 | 11.12 | 0 |
| fastapi | asgi | 1 | ok | 5091.66 | 19.62 | 19.12 | 24.24 | 24.59 | 0 |
| starlette | asgi | 1 | ok | 7123.92 | 14.02 | 13.40 | 18.32 | 18.45 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 11314.68 | 8.83 | 9.45 | 10.20 | 10.68 | 0 |
| litestar | asgi | 2 | ok | 9806.54 | 10.18 | 8.60 | 13.26 | 13.58 | 0 |
| fastapi | asgi | 2 | ok | 8652.76 | 11.54 | 10.16 | 15.24 | 15.55 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 19128.37 | 5.22 | 5.27 | 6.69 | 7.17 | 0 |
| starlette | asgi | 2 | ok | 11869.24 | 8.41 | 6.98 | 11.94 | 12.36 | 0 |
| orionis-asgi | asgi | 2 | ok | 19896.17 | 5.02 | 4.99 | 6.76 | 7.40 | 0 |
| litestar | asgi | 3 | ok | 9639.22 | 10.36 | 11.04 | 11.89 | 13.23 | 0 |
| orionis-asgi | asgi | 3 | ok | 26369.22 | 3.79 | 3.57 | 6.20 | 7.60 | 0 |
| fastapi | asgi | 3 | ok | 8681.87 | 11.50 | 12.16 | 13.72 | 15.30 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 27116.80 | 3.68 | 3.42 | 6.07 | 7.57 | 0 |
| starlette | asgi | 3 | ok | 11390.44 | 8.77 | 9.19 | 10.26 | 12.08 | 0 |
| orionis-asgi | asgi | 4 | ok | 25268.36 | 3.95 | 3.78 | 6.67 | 8.46 | 0 |
| fastapi | asgi | 4 | ok | 9198.44 | 10.86 | 11.63 | 16.93 | 19.67 | 0 |
| litestar | asgi | 4 | ok | 10278.83 | 9.72 | 10.63 | 16.47 | 17.83 | 0 |
| starlette | asgi | 4 | ok | 12093.38 | 8.26 | 8.61 | 13.90 | 16.24 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 25897.60 | 3.86 | 3.65 | 6.56 | 8.41 | 0 |
