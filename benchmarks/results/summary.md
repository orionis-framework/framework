# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 6940.59 | 14.39 | 13.56 | 17.53 | 17.92 | 0 |
| orionis-asgi | asgi | 1 | ok | 20274.47 | 4.93 | 4.05 | 8.09 | 8.41 | 0 |
| fastapi | asgi | 1 | ok | 6435.81 | 15.52 | 15.06 | 18.89 | 19.36 | 0 |
| starlette | asgi | 1 | ok | 9223.80 | 10.83 | 10.47 | 14.12 | 14.62 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 16656.17 | 6.00 | 6.14 | 7.83 | 8.00 | 0 |
| litestar | asgi | 2 | ok | 12724.41 | 7.85 | 6.49 | 10.57 | 10.73 | 0 |
| fastapi | asgi | 2 | ok | 11233.08 | 8.89 | 7.58 | 11.56 | 11.75 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 23600.47 | 4.23 | 4.35 | 5.76 | 6.06 | 0 |
| starlette | asgi | 2 | ok | 15320.62 | 6.52 | 6.52 | 9.14 | 11.19 | 0 |
| orionis-asgi | asgi | 2 | ok | 26253.01 | 3.80 | 3.81 | 5.09 | 5.64 | 0 |
| litestar | asgi | 3 | ok | 12235.10 | 8.16 | 8.58 | 9.45 | 11.24 | 0 |
| orionis-asgi | asgi | 3 | ok | 33426.08 | 2.99 | 2.84 | 4.82 | 6.01 | 0 |
| fastapi | asgi | 3 | ok | 11103.71 | 9.00 | 8.44 | 11.10 | 12.99 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 34583.77 | 2.89 | 2.72 | 4.72 | 5.90 | 0 |
| starlette | asgi | 3 | ok | 14556.14 | 6.86 | 6.98 | 8.53 | 9.69 | 0 |
| orionis-asgi | asgi | 4 | ok | 32362.86 | 3.09 | 2.91 | 5.19 | 6.63 | 0 |
| fastapi | asgi | 4 | ok | 11885.05 | 8.40 | 8.71 | 14.40 | 17.50 | 0 |
| litestar | asgi | 4 | ok | 13263.27 | 7.53 | 8.01 | 12.10 | 14.47 | 0 |
| starlette | asgi | 4 | ok | 15594.51 | 6.41 | 6.30 | 9.74 | 11.42 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 32609.11 | 3.06 | 2.90 | 5.29 | 6.85 | 0 |
