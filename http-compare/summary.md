# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 9936.99 | 10.06 | 9.83 | 11.51 | 11.67 | 0 |
| orionis-asgi | asgi | 1 | ok | 24831.36 | 4.02 | 4.31 | 4.85 | 5.26 | 0 |
| fastapi | asgi | 1 | ok | 9011.96 | 11.09 | 10.77 | 12.96 | 13.36 | 0 |
| starlette | asgi | 1 | ok | 12055.20 | 8.29 | 7.93 | 9.40 | 9.92 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 25048.18 | 3.99 | 3.95 | 4.53 | 4.67 | 0 |
| litestar | asgi | 2 | ok | 18449.72 | 5.42 | 5.10 | 6.47 | 6.94 | 0 |
| fastapi | asgi | 2 | ok | 16204.00 | 6.17 | 5.78 | 7.37 | 7.88 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 41120.83 | 2.43 | 2.48 | 2.99 | 3.47 | 0 |
| starlette | asgi | 2 | ok | 21837.04 | 4.58 | 4.22 | 5.48 | 5.78 | 0 |
| orionis-asgi | asgi | 2 | ok | 41269.57 | 2.42 | 2.38 | 3.09 | 3.50 | 0 |
| litestar | asgi | 3 | ok | 19648.30 | 5.09 | 4.97 | 6.51 | 7.71 | 0 |
| orionis-asgi | asgi | 3 | ok | 50990.90 | 1.96 | 1.87 | 3.14 | 3.85 | 0 |
| fastapi | asgi | 3 | ok | 17208.09 | 5.81 | 5.87 | 7.16 | 8.22 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 51296.06 | 1.95 | 1.83 | 3.25 | 4.11 | 0 |
| starlette | asgi | 3 | ok | 23420.64 | 4.27 | 4.15 | 5.58 | 6.32 | 0 |
| orionis-asgi | asgi | 4 | ok | 49362.03 | 2.02 | 1.90 | 3.55 | 4.63 | 0 |
| fastapi | asgi | 4 | ok | 18868.18 | 5.30 | 5.48 | 8.06 | 9.39 | 0 |
| litestar | asgi | 4 | ok | 21146.40 | 4.72 | 4.49 | 7.66 | 9.03 | 0 |
| starlette | asgi | 4 | ok | 24941.80 | 4.01 | 3.70 | 6.53 | 7.79 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 52028.78 | 1.92 | 1.80 | 3.35 | 4.43 | 0 |
