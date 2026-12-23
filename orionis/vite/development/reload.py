"""Filter backend reload events while Vite owns the frontend."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from watchfiles import DefaultFilter
from orionis.inertia.client.paths import client_directory
from orionis.vite.assets.paths import ApplicationVitePaths

if TYPE_CHECKING:
    from watchfiles import Change
    from orionis.foundation.contracts.application import IApplication


class HotReloadFilter(DefaultFilter):
    """Keep backend edits within the application's invalidation paths.

    Attributes
    ----------
    _frontend : tuple of pathlib.Path
        View and asset directories handled by Vite.
    _src : pathlib.Path
        Client source directory where scripts and styles use hot updates.
    _marker : pathlib.Path
        Development marker whose heartbeat must leave the HTTP worker running.
    """

    def __init__(self, app: IApplication, ignored: tuple[Path, ...]) -> None:
        """Resolve view directories and client paths once at watcher startup.

        Parameters
        ----------
        app : IApplication
            Application with a managed Vite server.
        ignored : tuple of pathlib.Path
            Framework output folders excluded from all development reloads.

        Returns
        -------
        None
            Store absolute paths without scanning the frontend tree.
        """
        root = Path(app.basePath).resolve()
        client = client_directory(app) if app.routePages else root
        views = app.config("view.paths")
        if not isinstance(views, (list, tuple)):
            views = ("resources/views",)
        self._frontend = (
            *((root / path).resolve() for path in views),
            *(client / "resources" / name for name in ("js", "css", "images", "fonts")),
        )
        self._src = client / "src"
        paths = ApplicationVitePaths(app)
        self._marker = paths.hot_file
        super().__init__(
            ignore_paths=(
                *ignored,
                paths.public_path / paths.build_directory,
                root / "storage/inertia",
                client / "storage/inertia/ssr",
            ),
        )

    def __call__(self, change: Change, path: str) -> bool:
        """Select backend events independently, including mixed save batches.

        Parameters
        ----------
        change : ``watchfiles.Change``
            File addition, modification or deletion.
        path : str
            Absolute path reported by the operating system.

        Returns
        -------
        bool
            True for backend changes requiring a new HTTP worker.
        """
        if not super().__call__(change, path):
            return False
        source = Path(path)
        if source == self._marker:
            return False
        suffix = source.suffix.lower()
        if suffix == ".py" or source.name == ".env":
            return True
        if suffix in {".vue", ".svelte", ".jsx", ".tsx"}:
            return False
        if source.is_relative_to(self._src) and suffix in {
            ".js",
            ".mjs",
            ".ts",
            ".mts",
            ".css",
            ".scss",
            ".sass",
            ".less",
        }:
            return False
        return not any(source.is_relative_to(folder) for folder in self._frontend)
