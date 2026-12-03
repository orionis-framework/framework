# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 7223.28 | 13.83 | 13.04 | 17.11 | 17.35 | 0 |
| orionis-asgi | asgi | 1 | ok | 19030.48 | 5.25 | 4.29 | 8.43 | 8.68 | 0 |
| fastapi | asgi | 1 | ok | 6408.50 | 15.59 | 14.97 | 19.03 | 19.46 | 0 |
| starlette | asgi | 1 | ok | 9418.61 | 10.61 | 10.19 | 14.13 | 14.36 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 19173.19 | 5.21 | 4.48 | 7.84 | 8.01 | 0 |
| litestar | asgi | 2 | ok | 12686.55 | 7.87 | 6.57 | 10.52 | 10.79 | 0 |
| fastapi | asgi | 2 | ok | 11252.80 | 8.88 | 7.60 | 11.49 | 11.67 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 23682.19 | 4.22 | 4.05 | 5.86 | 6.21 | 0 |
| starlette | asgi | 2 | ok | 15341.10 | 6.51 | 5.28 | 9.25 | 9.57 | 0 |
| orionis-asgi | asgi | 2 | ok | 25248.28 | 3.96 | 3.93 | 5.39 | 5.88 | 0 |
| litestar | asgi | 3 | ok | 12354.36 | 8.08 | 8.35 | 9.83 | 11.50 | 0 |
| orionis-asgi | asgi | 3 | ok | 33516.84 | 2.98 | 2.82 | 4.84 | 6.05 | 0 |
| fastapi | asgi | 3 | ok | 11086.85 | 9.01 | 9.04 | 11.48 | 12.46 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 34689.49 | 2.88 | 2.71 | 4.79 | 6.19 | 0 |
| starlette | asgi | 3 | ok | 14633.64 | 6.83 | 7.24 | 7.96 | 9.81 | 0 |
| orionis-asgi | asgi | 4 | ok | 32522.69 | 3.07 | 2.91 | 5.18 | 6.61 | 0 |
| fastapi | asgi | 4 | ok | 11745.43 | 8.50 | 7.47 | 14.03 | 16.29 | 0 |
| litestar | asgi | 4 | ok | 13112.34 | 7.62 | 7.13 | 14.52 | 17.84 | 0 |
| starlette | asgi | 4 | ok | 15787.41 | 6.33 | 6.69 | 9.82 | 11.76 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 33451.42 | 2.99 | 2.83 | 5.09 | 6.54 | 0 |
