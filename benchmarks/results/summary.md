# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 3992.85 | 25.01 | 23.84 | 30.42 | 31.12 | 0 |
| orionis-asgi | asgi | 1 | ok | 10106.15 | 9.88 | 8.48 | 13.92 | 14.35 | 0 |
| fastapi | asgi | 1 | ok | 3744.61 | 26.66 | 25.76 | 32.07 | 32.55 | 0 |
| starlette | asgi | 1 | ok | 4784.53 | 20.87 | 20.00 | 26.01 | 26.54 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 8880.74 | 11.25 | 11.33 | 14.12 | 14.41 | 0 |
| litestar | asgi | 2 | ok | 7203.78 | 13.86 | 12.03 | 17.47 | 18.02 | 0 |
| fastapi | asgi | 2 | ok | 6591.03 | 15.14 | 13.58 | 21.94 | 22.51 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 15512.13 | 6.44 | 6.52 | 7.71 | 8.42 | 0 |
| starlette | asgi | 2 | ok | 8331.49 | 11.99 | 10.17 | 15.90 | 16.29 | 0 |
| orionis-asgi | asgi | 2 | ok | 16005.40 | 6.24 | 6.25 | 8.18 | 9.12 | 0 |
| litestar | asgi | 3 | ok | 7970.37 | 12.53 | 12.26 | 14.23 | 15.58 | 0 |
| orionis-asgi | asgi | 3 | ok | 21006.67 | 4.75 | 4.55 | 7.33 | 8.82 | 0 |
| fastapi | asgi | 3 | ok | 7183.25 | 13.90 | 13.91 | 16.31 | 18.63 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 21510.82 | 4.64 | 4.45 | 7.11 | 8.70 | 0 |
| starlette | asgi | 3 | ok | 9178.27 | 10.88 | 10.99 | 12.79 | 14.41 | 0 |
| orionis-asgi | asgi | 4 | ok | 20886.51 | 4.78 | 4.57 | 7.83 | 9.77 | 0 |
| fastapi | asgi | 4 | ok | 8139.36 | 12.27 | 12.87 | 18.40 | 22.49 | 0 |
| litestar | asgi | 4 | ok | 9019.24 | 11.07 | 11.30 | 18.20 | 22.31 | 0 |
| starlette | asgi | 4 | ok | 10416.53 | 9.59 | 9.24 | 14.84 | 17.84 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 21389.54 | 4.67 | 4.44 | 7.79 | 9.73 | 0 |
