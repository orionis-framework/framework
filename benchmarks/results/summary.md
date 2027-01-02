# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 6747.71 | 14.81 | 14.28 | 18.52 | 19.21 | 0 |
| orionis-asgi | asgi | 1 | ok | 18016.62 | 5.55 | 4.64 | 8.88 | 9.38 | 0 |
| fastapi | asgi | 1 | ok | 5940.03 | 16.82 | 16.02 | 20.36 | 20.81 | 0 |
| starlette | asgi | 1 | ok | 8897.80 | 11.23 | 10.83 | 14.63 | 15.17 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 15876.13 | 6.29 | 6.39 | 8.63 | 8.84 | 0 |
| litestar | asgi | 2 | ok | 11780.28 | 8.48 | 7.32 | 11.58 | 11.89 | 0 |
| fastapi | asgi | 2 | ok | 11167.00 | 8.94 | 8.06 | 13.26 | 13.57 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 23598.02 | 4.23 | 4.37 | 5.28 | 5.86 | 0 |
| starlette | asgi | 2 | ok | 14153.70 | 7.06 | 5.81 | 10.07 | 10.40 | 0 |
| orionis-asgi | asgi | 2 | ok | 23300.26 | 4.29 | 4.20 | 5.95 | 6.44 | 0 |
| litestar | asgi | 3 | ok | 11550.93 | 8.65 | 8.79 | 10.36 | 11.01 | 0 |
| orionis-asgi | asgi | 3 | ok | 33091.70 | 3.02 | 2.86 | 4.86 | 5.99 | 0 |
| fastapi | asgi | 3 | ok | 10867.26 | 9.19 | 9.53 | 10.92 | 11.70 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 33477.39 | 2.98 | 2.79 | 4.86 | 6.18 | 0 |
| starlette | asgi | 3 | ok | 14043.20 | 7.11 | 7.13 | 8.77 | 10.20 | 0 |
| orionis-asgi | asgi | 4 | ok | 30477.40 | 3.28 | 3.11 | 5.59 | 7.25 | 0 |
| fastapi | asgi | 4 | ok | 10695.67 | 9.34 | 9.59 | 14.70 | 19.93 | 0 |
| litestar | asgi | 4 | ok | 11797.19 | 8.47 | 8.71 | 13.54 | 16.59 | 0 |
| starlette | asgi | 4 | ok | 14394.45 | 6.94 | 7.18 | 10.43 | 12.28 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 31252.59 | 3.20 | 3.01 | 5.40 | 7.04 | 0 |
