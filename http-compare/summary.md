# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8210.59 | 12.17 | 11.88 | 12.78 | 13.13 | 0 |
| orionis-asgi | asgi | 1 | ok | 26026.85 | 3.84 | 3.73 | 4.65 | 4.98 | 0 |
| fastapi | asgi | 1 | ok | 7255.38 | 13.77 | 13.48 | 14.41 | 14.48 | 0 |
| starlette | asgi | 1 | ok | 9760.83 | 10.24 | 10.02 | 10.70 | 10.79 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23449.00 | 4.26 | 4.44 | 4.89 | 5.04 | 0 |
| litestar | asgi | 2 | ok | 15768.73 | 6.34 | 6.07 | 7.08 | 7.17 | 0 |
| fastapi | asgi | 2 | ok | 13808.69 | 7.24 | 6.99 | 7.99 | 8.13 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37188.60 | 2.69 | 2.66 | 3.39 | 3.85 | 0 |
| starlette | asgi | 2 | ok | 18489.93 | 5.40 | 5.13 | 5.97 | 6.52 | 0 |
| orionis-asgi | asgi | 2 | ok | 38497.18 | 2.60 | 2.60 | 3.20 | 3.65 | 0 |
| litestar | asgi | 3 | ok | 17371.42 | 5.75 | 6.13 | 7.08 | 8.53 | 0 |
| orionis-asgi | asgi | 3 | ok | 47717.37 | 2.09 | 2.02 | 3.17 | 3.93 | 0 |
| fastapi | asgi | 3 | ok | 15410.62 | 6.48 | 6.88 | 7.93 | 8.63 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 49723.19 | 2.01 | 1.92 | 3.06 | 3.83 | 0 |
| starlette | asgi | 3 | ok | 20644.20 | 4.84 | 5.02 | 5.87 | 6.74 | 0 |
| orionis-asgi | asgi | 4 | ok | 44817.08 | 2.23 | 2.12 | 3.83 | 4.92 | 0 |
| fastapi | asgi | 4 | ok | 16105.80 | 6.20 | 7.11 | 11.53 | 11.97 | 0 |
| litestar | asgi | 4 | ok | 17690.07 | 5.65 | 6.30 | 8.72 | 9.42 | 0 |
| starlette | asgi | 4 | ok | 21425.61 | 4.66 | 5.10 | 6.80 | 7.62 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 46793.81 | 2.14 | 2.01 | 3.80 | 4.96 | 0 |
