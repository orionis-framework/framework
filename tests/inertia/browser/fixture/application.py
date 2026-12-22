"""Boot a disposable Inertia application for a real Granian listener."""

import os
from pathlib import Path

from orionis import Application
from orionis.foundation.enums import Lifespan, Runtime
from orionis.http.client.contracts.manager import IHttpManager


def build() -> Application:
    """Select browser-test settings before opening a listener.

    Returns
    -------
    Application
        The configured application for the browser worker.
    """
    dev_origin = os.environ.get("INERTIA_DEV_ORIGIN") or None
    ssr_url = os.environ.get("INERTIA_SSR_URL") or None
    app = Application(base_path=Path(__file__).parent)
    app.withConfigApp(
        env="development" if dev_origin else "production",
        debug=bool(dev_origin),
    )
    app.withConfigSession(driver="memory")
    app.withRouting(inertia="pages.py", api="api.py", web="web.py", health="/up")
    app.withConfigInertia(
        entry=os.environ["INERTIA_ENTRY"],
        dev_origin=dev_origin,
        ssr_url=ssr_url,
        ssr_required=bool(ssr_url),
        devtools=bool(dev_origin),
        live=True,
    )
    if ssr_url:
        app.withConfigHttpClient(allowed_origins=(ssr_url,))

        async def check_renderer() -> None:
            """Verify SSR readiness through the application's HTTP client.

            Returns
            -------
            None
                Initialize the transport before timing the first render.

            Raises
            ------
            RuntimeError
                If the renderer rejects the readiness request.
            """
            client = await app.make(IHttpManager)
            result = await client.baseUrl(ssr_url).get("/health")
            if not result.ok():
                message = "The SSR renderer failed the readiness check."
                raise RuntimeError(message)

        app.on(Lifespan.STARTUP, check_renderer, runtime=Runtime.HTTP)
    app.create()
    return app


app = build()
