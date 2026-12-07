# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 4159.09 | 24.01 | 23.41 | 29.21 | 29.73 | 0 |
| orionis-asgi | asgi | 1 | ok | 10753.24 | 9.29 | 7.66 | 13.54 | 13.98 | 0 |
| fastapi | asgi | 1 | ok | 3697.75 | 27.00 | 25.93 | 32.10 | 32.54 | 0 |
| starlette | asgi | 1 | ok | 4910.94 | 20.34 | 19.53 | 25.49 | 25.75 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 9430.62 | 10.59 | 10.24 | 13.79 | 14.01 | 0 |
| litestar | asgi | 2 | ok | 7187.68 | 13.89 | 12.48 | 21.36 | 21.78 | 0 |
| fastapi | asgi | 2 | ok | 6621.03 | 15.08 | 13.49 | 18.70 | 19.24 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 15445.00 | 6.47 | 6.47 | 7.70 | 8.43 | 0 |
| starlette | asgi | 2 | ok | 8446.31 | 11.82 | 10.07 | 15.42 | 15.88 | 0 |
| orionis-asgi | asgi | 2 | ok | 16248.72 | 6.15 | 6.13 | 7.92 | 8.68 | 0 |
| litestar | asgi | 3 | ok | 8036.64 | 12.43 | 12.39 | 14.66 | 15.43 | 0 |
| orionis-asgi | asgi | 3 | ok | 21126.88 | 4.73 | 4.58 | 7.22 | 8.72 | 0 |
| fastapi | asgi | 3 | ok | 7259.62 | 13.75 | 13.17 | 15.79 | 16.90 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 21634.34 | 4.62 | 4.39 | 6.90 | 8.39 | 0 |
| starlette | asgi | 3 | ok | 9242.37 | 10.80 | 10.80 | 12.25 | 14.05 | 0 |
| orionis-asgi | asgi | 4 | ok | 20937.80 | 4.77 | 4.56 | 7.89 | 9.78 | 0 |
| fastapi | asgi | 4 | ok | 8202.33 | 12.17 | 12.21 | 19.73 | 25.28 | 0 |
| litestar | asgi | 4 | ok | 9034.49 | 11.05 | 11.07 | 21.42 | 23.02 | 0 |
| starlette | asgi | 4 | ok | 10433.80 | 9.57 | 9.61 | 14.89 | 18.76 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 21388.44 | 4.67 | 4.44 | 7.76 | 9.75 | 0 |
