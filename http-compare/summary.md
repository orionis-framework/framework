# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 4174.00 | 23.93 | 23.22 | 29.01 | 29.41 | 0 |
| orionis-asgi | asgi | 1 | ok | 10671.87 | 9.36 | 7.83 | 13.45 | 13.77 | 0 |
| fastapi | asgi | 1 | ok | 3732.93 | 26.74 | 25.15 | 31.50 | 31.65 | 0 |
| starlette | asgi | 1 | ok | 4853.69 | 20.57 | 19.49 | 25.36 | 25.58 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 9192.38 | 10.87 | 11.45 | 14.09 | 14.27 | 0 |
| litestar | asgi | 2 | ok | 7347.99 | 13.59 | 11.80 | 17.22 | 17.50 | 0 |
| fastapi | asgi | 2 | ok | 6735.80 | 14.82 | 14.48 | 21.53 | 21.91 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 15668.87 | 6.38 | 6.44 | 7.72 | 8.42 | 0 |
| starlette | asgi | 2 | ok | 8400.52 | 11.89 | 11.73 | 17.94 | 18.62 | 0 |
| orionis-asgi | asgi | 2 | ok | 16408.50 | 6.09 | 6.11 | 7.68 | 8.46 | 0 |
| litestar | asgi | 3 | ok | 8165.44 | 12.23 | 12.15 | 13.90 | 17.06 | 0 |
| orionis-asgi | asgi | 3 | ok | 21324.07 | 4.68 | 4.53 | 7.10 | 8.51 | 0 |
| fastapi | asgi | 3 | ok | 7332.44 | 13.62 | 13.64 | 17.15 | 17.94 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 21658.48 | 4.61 | 4.49 | 7.08 | 8.61 | 0 |
| starlette | asgi | 3 | ok | 9336.62 | 10.70 | 10.82 | 11.76 | 12.77 | 0 |
| orionis-asgi | asgi | 4 | ok | 21181.46 | 4.72 | 4.51 | 7.74 | 9.73 | 0 |
| fastapi | asgi | 4 | ok | 8331.72 | 11.98 | 12.01 | 22.07 | 24.05 | 0 |
| litestar | asgi | 4 | ok | 9146.63 | 10.92 | 10.92 | 16.69 | 20.58 | 0 |
| starlette | asgi | 4 | ok | 10589.31 | 9.43 | 9.50 | 14.60 | 16.99 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 21470.83 | 4.65 | 4.42 | 7.75 | 9.63 | 0 |
