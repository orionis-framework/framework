# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 4798.89 | 20.81 | 19.91 | 23.69 | 26.48 | 0 |
| orionis-asgi | asgi | 1 | ok | 12007.33 | 8.32 | 8.41 | 10.76 | 11.24 | 0 |
| fastapi | asgi | 1 | ok | 4322.10 | 23.11 | 22.14 | 25.56 | 29.43 | 0 |
| starlette | asgi | 1 | ok | 5782.04 | 17.28 | 16.86 | 19.89 | 21.92 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 11375.51 | 8.78 | 9.00 | 10.24 | 10.76 | 0 |
| litestar | asgi | 2 | ok | 8588.38 | 11.63 | 10.38 | 18.04 | 18.57 | 0 |
| fastapi | asgi | 2 | ok | 7927.66 | 12.60 | 11.74 | 15.40 | 15.77 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 20004.68 | 4.99 | 5.11 | 5.91 | 6.69 | 0 |
| starlette | asgi | 2 | ok | 10150.04 | 9.84 | 8.90 | 12.81 | 13.46 | 0 |
| orionis-asgi | asgi | 2 | ok | 20412.08 | 4.89 | 4.87 | 6.36 | 7.18 | 0 |
| litestar | asgi | 3 | ok | 9443.39 | 10.58 | 10.26 | 12.53 | 15.73 | 0 |
| orionis-asgi | asgi | 3 | ok | 26478.46 | 3.77 | 3.60 | 5.93 | 7.21 | 0 |
| fastapi | asgi | 3 | ok | 8674.28 | 11.52 | 12.14 | 13.28 | 15.00 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 28003.11 | 3.57 | 3.42 | 5.66 | 7.02 | 0 |
| starlette | asgi | 3 | ok | 11258.07 | 8.87 | 9.15 | 10.16 | 11.85 | 0 |
| orionis-asgi | asgi | 4 | ok | 25643.26 | 3.90 | 3.69 | 6.60 | 8.29 | 0 |
| fastapi | asgi | 4 | ok | 9549.26 | 10.46 | 10.08 | 16.18 | 21.67 | 0 |
| litestar | asgi | 4 | ok | 10647.94 | 9.38 | 7.99 | 17.87 | 20.53 | 0 |
| starlette | asgi | 4 | ok | 12594.61 | 7.93 | 8.26 | 13.10 | 14.54 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 27546.14 | 3.63 | 3.42 | 6.26 | 8.01 | 0 |
