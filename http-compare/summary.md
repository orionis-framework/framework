# HTTP framework comparison

| Framework | Interface | Workers | Status | Requests/s | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| litestar | asgi | 1 | ok | 8234.83 | 12.13 | 11.94 | 12.66 | 12.92 | 0 |
| orionis-asgi | asgi | 1 | ok | 26529.48 | 3.77 | 3.67 | 4.51 | 4.90 | 0 |
| fastapi | asgi | 1 | ok | 7282.43 | 13.72 | 13.46 | 14.43 | 14.50 | 0 |
| starlette | asgi | 1 | ok | 9890.84 | 10.10 | 9.93 | 10.58 | 10.62 | 0 |
| orionis-rsgi | rsgi | 1 | ok | 23491.73 | 4.25 | 4.49 | 4.86 | 4.98 | 0 |
| litestar | asgi | 2 | ok | 15796.35 | 6.33 | 6.07 | 7.01 | 7.10 | 0 |
| fastapi | asgi | 2 | ok | 13960.61 | 7.16 | 6.83 | 7.92 | 8.01 | 0 |
| orionis-rsgi | rsgi | 2 | ok | 38062.95 | 2.63 | 2.61 | 3.32 | 3.82 | 0 |
| starlette | asgi | 2 | ok | 18814.66 | 5.31 | 5.05 | 6.73 | 6.81 | 0 |
| orionis-asgi | asgi | 2 | ok | 39325.70 | 2.54 | 2.48 | 3.34 | 3.76 | 0 |
| litestar | asgi | 3 | ok | 17451.06 | 5.73 | 5.78 | 7.39 | 8.18 | 0 |
| orionis-asgi | asgi | 3 | ok | 48529.91 | 2.06 | 1.98 | 3.06 | 3.80 | 0 |
| fastapi | asgi | 3 | ok | 15497.78 | 6.45 | 6.63 | 7.77 | 8.67 | 0 |
| orionis-rsgi | rsgi | 3 | ok | 50500.52 | 1.98 | 1.86 | 3.04 | 3.87 | 0 |
| starlette | asgi | 3 | ok | 20841.22 | 4.79 | 5.14 | 5.58 | 6.95 | 0 |
| orionis-asgi | asgi | 4 | ok | 45400.27 | 2.20 | 2.09 | 3.79 | 4.88 | 0 |
| fastapi | asgi | 4 | ok | 16115.59 | 6.20 | 7.23 | 9.31 | 11.24 | 0 |
| litestar | asgi | 4 | ok | 18283.77 | 5.47 | 6.13 | 10.11 | 10.69 | 0 |
| starlette | asgi | 4 | ok | 21373.22 | 4.68 | 4.93 | 6.94 | 7.86 | 0 |
| orionis-rsgi | rsgi | 4 | ok | 47309.83 | 2.11 | 1.99 | 3.77 | 4.95 | 0 |
