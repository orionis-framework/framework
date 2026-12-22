"""Run one of two native page workers sharing a Redis session cache."""

import os
from pathlib import Path

from orionis import Application
from rooms import REDIS_HOST, REDIS_PORT

app = Application(base_path=Path.cwd())
app.withConfigApp(env="production", debug=False)
app.withConfigCache(
    default="redis",
    prefix=os.environ["LIVE_NAMESPACE"],
    stores={
        "redis": {"driver": "redis", "endpoint": REDIS_HOST, "port": REDIS_PORT},
    },
)
# A browser may fetch its favicon while opening the event stream. Avoid
# competing renewals on unchanged reads. Membership writes still use CAS.
app.withConfigSession(
    driver="cache",
    cache="redis",
    track_previous_url=False,
    renewal_interval=60,
)
app.withConfigHttp(csrf={"xsrf_cookie": True})
app.withRouting(web="web.py", inertia="pages.py", health="/up")
app.withConfigInertia(live=True)
app.create()
