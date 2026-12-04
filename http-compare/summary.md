# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8132.10 | 12.29 | 12.06 | 12.89 | 13.34 | 0 |
| orionis-asgi | asgi | 1 | ok | 27021.09 | 3.70 | 3.58 | 4.52 | 4.91 | 0 |
| fastapi | asgi | 1 | ok | 7269.22 | 13.74 | 13.49 | 14.42 | 14.51 | 0 |
| starlette | asgi | 1 | ok | 9809.29 | 10.19 | 9.98 | 10.68 | 10.74 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 22822.20 | 4.38 | 4.60 | 4.95 | 5.10 | 0 |
| litestar | asgi | 2 | ok | 15588.43 | 6.41 | 6.19 | 7.10 | 7.32 | 0 |
| fastapi | asgi | 2 | ok | 13704.30 | 7.29 | 7.11 | 8.05 | 8.17 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 37504.40 | 2.66 | 2.65 | 3.38 | 3.83 | 0 |
| starlette | asgi | 2 | ok | 18506.06 | 5.40 | 5.22 | 6.01 | 6.14 | 0 |
| orionis-asgi | asgi | 2 | ok | 38749.70 | 2.58 | 2.57 | 3.22 | 3.69 | 0 |
| litestar | asgi | 3 | ok | 17514.75 | 5.71 | 5.96 | 6.99 | 8.45 | 0 |
| orionis-asgi | asgi | 3 | ok | 48543.95 | 2.06 | 1.98 | 2.99 | 3.65 | 0 |
| fastapi | asgi | 3 | ok | 15365.69 | 6.50 | 6.90 | 7.97 | 9.20 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 49236.85 | 2.03 | 1.92 | 3.08 | 3.81 | 0 |
| starlette | asgi | 3 | ok | 20544.14 | 4.86 | 5.08 | 5.92 | 7.06 | 0 |
| orionis-asgi | asgi | 4 | ok | 44957.60 | 2.22 | 2.10 | 3.84 | 4.98 | 0 |
| fastapi | asgi | 4 | ok | 15985.65 | 6.25 | 6.70 | 10.07 | 11.26 | 0 |
| litestar | asgi | 4 | ok | 17714.87 | 5.64 | 5.99 | 8.23 | 9.37 | 0 |
| starlette | asgi | 4 | ok | 21336.42 | 4.68 | 4.91 | 6.98 | 7.76 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 46631.75 | 2.14 | 2.02 | 3.78 | 5.01 | 0 |
