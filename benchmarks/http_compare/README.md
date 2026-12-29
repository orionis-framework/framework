# HTTP benchmarks

Compare throughput and latency for `GET /` with 1–4 workers. Each application returns `200 OK` and the same 11-byte `Hello World` response.

| Application | Interface | Server |
| --- | --- | --- |
| [Orionis](apps/orionis/app.py) | RSGI and ASGI | Granian |
| [FastAPI](apps/fastapi/app.py) | ASGI | Uvicorn |
| [Litestar](apps/litestar/app.py) | ASGI | Uvicorn |
| [Starlette](apps/starlette/app.py) | ASGI | Uvicorn |
