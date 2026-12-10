# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 4075.76 | 24.50 | 23.28 | 29.32 | 30.02 | 0 |
| orionis-asgi | asgi | 1 | ok | 10431.84 | 9.57 | 8.48 | 13.85 | 14.17 | 0 |
| fastapi | asgi | 1 | ok | 3749.41 | 26.63 | 25.30 | 31.95 | 32.40 | 0 |
| starlette | asgi | 1 | ok | 4854.12 | 20.57 | 19.68 | 25.57 | 25.96 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 8995.13 | 11.10 | 11.84 | 13.84 | 14.07 | 0 |
| litestar | asgi | 2 | ok | 7330.93 | 13.62 | 11.93 | 17.21 | 17.75 | 0 |
| fastapi | asgi | 2 | ok | 6680.60 | 14.95 | 14.44 | 22.65 | 23.13 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 15776.84 | 6.33 | 6.36 | 7.62 | 8.35 | 0 |
| starlette | asgi | 2 | ok | 8495.48 | 11.76 | 10.11 | 15.23 | 15.60 | 0 |
| orionis-asgi | asgi | 2 | ok | 16060.96 | 6.22 | 6.21 | 7.63 | 8.43 | 0 |
| litestar | asgi | 3 | ok | 8046.44 | 12.41 | 12.93 | 14.22 | 15.83 | 0 |
| orionis-asgi | asgi | 3 | ok | 21550.94 | 4.63 | 4.49 | 6.85 | 8.14 | 0 |
| fastapi | asgi | 3 | ok | 7325.24 | 13.63 | 12.52 | 17.43 | 19.31 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 21785.89 | 4.58 | 4.38 | 7.06 | 8.38 | 0 |
| starlette | asgi | 3 | ok | 9412.95 | 10.61 | 10.72 | 13.24 | 14.10 | 0 |
| orionis-asgi | asgi | 4 | ok | 21177.41 | 4.72 | 4.50 | 7.76 | 9.64 | 0 |
| fastapi | asgi | 4 | ok | 8233.78 | 12.13 | 12.13 | 17.79 | 20.46 | 0 |
| litestar | asgi | 4 | ok | 9161.27 | 10.90 | 10.82 | 18.83 | 21.82 | 0 |
| starlette | asgi | 4 | ok | 10692.84 | 9.34 | 9.43 | 14.12 | 17.11 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 21814.75 | 4.58 | 4.36 | 7.65 | 9.58 | 0 |
