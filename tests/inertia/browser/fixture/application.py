"""Boot a disposable Inertia application for a real Granian listener."""

import os
from pathlib import Path

from orionis import Application


def build() -> Application:
    """Select browser-test settings before opening a listener."""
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
    app.create()
    return app


app = build()
