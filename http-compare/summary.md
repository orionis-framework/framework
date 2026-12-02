# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8187.13 | 12.21 | 11.97 | 12.89 | 13.28 | 0 |
| orionis-asgi | asgi | 1 | ok | 25778.85 | 3.88 | 3.79 | 4.68 | 5.09 | 0 |
| fastapi | asgi | 1 | ok | 7231.15 | 13.82 | 13.57 | 14.63 | 14.76 | 0 |
| starlette | asgi | 1 | ok | 9955.98 | 10.04 | 9.96 | 10.69 | 10.77 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23104.15 | 4.33 | 4.55 | 4.97 | 5.14 | 0 |
| litestar | asgi | 2 | ok | 15318.59 | 6.52 | 6.34 | 7.27 | 7.67 | 0 |
| fastapi | asgi | 2 | ok | 13625.94 | 7.33 | 7.83 | 9.19 | 9.34 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 36334.66 | 2.75 | 2.73 | 3.44 | 3.80 | 0 |
| starlette | asgi | 2 | ok | 18274.26 | 5.47 | 5.29 | 6.08 | 6.23 | 0 |
| orionis-asgi | asgi | 2 | ok | 37877.29 | 2.64 | 2.61 | 3.27 | 3.72 | 0 |
| litestar | asgi | 3 | ok | 17371.65 | 5.75 | 5.97 | 6.86 | 8.20 | 0 |
| orionis-asgi | asgi | 3 | ok | 48090.04 | 2.08 | 2.01 | 3.09 | 3.81 | 0 |
| fastapi | asgi | 3 | ok | 15278.10 | 6.54 | 6.64 | 8.31 | 8.96 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 49612.88 | 2.01 | 1.95 | 3.07 | 3.90 | 0 |
| starlette | asgi | 3 | ok | 20292.56 | 4.92 | 5.04 | 5.93 | 6.90 | 0 |
| orionis-asgi | asgi | 4 | ok | 44771.93 | 2.23 | 2.12 | 3.80 | 5.01 | 0 |
| fastapi | asgi | 4 | ok | 15616.94 | 6.40 | 7.35 | 11.04 | 11.86 | 0 |
| litestar | asgi | 4 | ok | 17707.80 | 5.64 | 6.61 | 8.94 | 11.53 | 0 |
| starlette | asgi | 4 | ok | 21192.01 | 4.72 | 5.11 | 7.03 | 8.02 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 46456.40 | 2.15 | 2.03 | 3.84 | 5.04 | 0 |
