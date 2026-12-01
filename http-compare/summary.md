# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8247.94 | 12.12 | 11.84 | 12.62 | 13.26 | 0 |
| orionis-asgi | asgi | 1 | ok | 27102.20 | 3.69 | 3.58 | 4.51 | 4.88 | 0 |
| fastapi | asgi | 1 | ok | 7361.80 | 13.57 | 13.37 | 14.33 | 14.40 | 0 |
| starlette | asgi | 1 | ok | 9865.96 | 10.13 | 9.92 | 10.58 | 10.63 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23332.30 | 4.28 | 4.50 | 4.87 | 5.00 | 0 |
| litestar | asgi | 2 | ok | 15858.34 | 6.30 | 6.05 | 6.99 | 7.09 | 0 |
| fastapi | asgi | 2 | ok | 13950.48 | 7.16 | 6.90 | 7.84 | 7.99 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37795.45 | 2.64 | 2.60 | 3.44 | 3.89 | 0 |
| starlette | asgi | 2 | ok | 18783.51 | 5.32 | 5.11 | 5.94 | 6.89 | 0 |
| orionis-asgi | asgi | 2 | ok | 38975.88 | 2.56 | 2.52 | 3.24 | 3.70 | 0 |
| litestar | asgi | 3 | ok | 17567.02 | 5.69 | 6.09 | 6.93 | 7.72 | 0 |
| orionis-asgi | asgi | 3 | ok | 48401.25 | 2.06 | 1.99 | 3.04 | 3.79 | 0 |
| fastapi | asgi | 3 | ok | 15377.78 | 6.50 | 6.81 | 7.80 | 9.02 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 49974.05 | 2.00 | 1.88 | 3.10 | 3.86 | 0 |
| starlette | asgi | 3 | ok | 20676.15 | 4.83 | 4.87 | 6.21 | 6.86 | 0 |
| orionis-asgi | asgi | 4 | ok | 44913.48 | 2.22 | 2.12 | 3.83 | 4.95 | 0 |
| fastapi | asgi | 4 | ok | 15724.57 | 6.35 | 7.22 | 11.88 | 12.27 | 0 |
| litestar | asgi | 4 | ok | 18007.34 | 5.55 | 5.21 | 10.23 | 10.86 | 0 |
| starlette | asgi | 4 | ok | 21680.23 | 4.61 | 4.66 | 7.05 | 8.08 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47059.60 | 2.12 | 2.02 | 3.74 | 5.04 | 0 |
