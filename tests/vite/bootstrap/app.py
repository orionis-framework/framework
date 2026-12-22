"""Create the disposable Orionis application used by the provider tests."""

from pathlib import Path

from orionis import Application


app = Application(base_path=Path(__file__).resolve().parents[1])
app.create()
