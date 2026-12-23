# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 9638.70 | 10.37 | 10.06 | 11.91 | 12.21 | 0 |
| orionis-asgi | asgi | 1 | ok | 25330.40 | 3.95 | 4.27 | 4.80 | 5.18 | 0 |
| fastapi | asgi | 1 | ok | 8610.95 | 11.60 | 11.37 | 13.31 | 13.73 | 0 |
| starlette | asgi | 1 | ok | 11620.86 | 8.60 | 8.41 | 9.94 | 10.54 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 24429.98 | 4.09 | 4.02 | 4.57 | 5.15 | 0 |
| litestar | asgi | 2 | ok | 17619.77 | 5.67 | 5.10 | 6.77 | 7.87 | 0 |
| fastapi | asgi | 2 | ok | 15490.61 | 6.45 | 5.93 | 7.54 | 8.73 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 41001.15 | 2.44 | 2.42 | 3.12 | 3.74 | 0 |
| starlette | asgi | 2 | ok | 20941.82 | 4.77 | 4.50 | 5.87 | 6.46 | 0 |
| orionis-asgi | asgi | 2 | ok | 40753.56 | 2.45 | 2.46 | 3.16 | 3.72 | 0 |
| litestar | asgi | 3 | ok | 19238.42 | 5.19 | 4.99 | 6.96 | 8.04 | 0 |
| orionis-asgi | asgi | 3 | ok | 50122.84 | 1.99 | 1.89 | 3.26 | 4.13 | 0 |
| fastapi | asgi | 3 | ok | 16970.36 | 5.89 | 5.79 | 7.37 | 8.53 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 51168.71 | 1.95 | 1.83 | 3.30 | 4.30 | 0 |
| starlette | asgi | 3 | ok | 22739.09 | 4.39 | 4.48 | 6.08 | 7.12 | 0 |
| orionis-asgi | asgi | 4 | ok | 48108.33 | 2.08 | 1.97 | 3.57 | 4.63 | 0 |
| fastapi | asgi | 4 | ok | 17730.15 | 5.63 | 5.76 | 9.44 | 10.81 | 0 |
| litestar | asgi | 4 | ok | 20155.04 | 4.96 | 4.91 | 8.12 | 9.50 | 0 |
| starlette | asgi | 4 | ok | 24167.73 | 4.13 | 3.97 | 6.78 | 8.87 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 49238.36 | 2.03 | 1.90 | 3.59 | 4.65 | 0 |
