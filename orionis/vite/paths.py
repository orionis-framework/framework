"""Resolve the filesystem paths and URLs shared with the Vite plugin."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from orionis.foundation.config.vite import ViteConfig
from orionis.vite.files import inside_project

from orionis.foundation.contracts.application import IApplication  # noqa: TC001


@dataclass(frozen=True, slots=True)
class VitePaths:
    """
    Store the Vite locations resolved for one Orionis application.

    Attributes
    ----------
    root : pathlib.Path
        Absolute application root.
    public_path : pathlib.Path
        Absolute directory of the public disk.
    public_url : str
        Browser URL prefix for the public disk.
    hot_file : pathlib.Path
        Absolute path to the development marker.
    development : bool
        Whether the application can use a live Vite server.
    build_directory : str
        Output directory relative to the public disk.
    manifest_filename : str
        Manifest path relative to the output directory.
    """

    root: Path
    public_path: Path
    public_url: str
    hot_file: Path
    development: bool
    build_directory: str = "build"
    manifest_filename: str = ".vite/manifest.json"

    dev_origin: str | None = None
    """Restrict proxied development assets to the configured origin."""

    def asDict(self) -> dict[str, str]:  # NOSONAR - Orionis public API
        """
        Serialize the path settings for the Vite plugin.

        Returns
        -------
        dict[str, str]
            Camel-case fields emitted by ``vite:paths``.
        """
        return {
            "root": str(self.root),
            "publicPath": str(self.public_path),
            "publicUrl": self.public_url,
            "hotFile": str(self.hot_file),
            "buildDirectory": self.build_directory,
            "manifestFilename": self.manifest_filename,
        }


class ApplicationVitePaths(VitePaths):
    """Bind the immutable path settings to the running application."""

    def __init__(self, app: IApplication) -> None:
        """
        Resolve Vite settings once on the first request for application paths.

        Parameters
        ----------
        app : ``IApplication``
            Orionis application that provides paths and configuration.

        Returns
        -------
        None
            Store the locations and development mode shared across requests.

        Raises
        ------
        TypeError
            If a configured section is not a mapping.
        ValueError
            If a configured path or URL is invalid.
        """
        root = Path(app.basePath).resolve()
        disk = app.config("filesystems.disks.public")
        if disk is None:
            disk = {}
        if not isinstance(disk, Mapping):
            message = "filesystems.disks.public must be a mapping."
            raise TypeError(message)
        path = (root / disk.get("path", "storage/app/public")).absolute()
        url = disk.get("url", "/static").strip()
        parts = urlsplit(url)
        absolute = bool(parts.scheme or parts.netloc)
        if (
            parts.query
            or parts.fragment
            or "\\" in url
            or (
                absolute
                and (
                    parts.scheme not in {"https", "http"}
                    or not parts.hostname
                    or parts.username is not None
                )
            )
        ):
            message = "The public disk URL must be a path or an HTTP(S) base URL."
            raise ValueError(message)
        if not absolute:
            url = "/" + url.strip("/")
        env = app.config("app.env")
        development = (
            str(getattr(env, "value", env)).casefold() == "development"
            and app.isDebug()
            and not app.isProduction()
        )
        options = app.config("vite")
        if options is not None and not isinstance(options, Mapping):
            message = "vite must be a mapping."
            raise TypeError(message)
        settings = ViteConfig(**(options or {}))
        super().__init__(
            root=root,
            public_path=path,
            public_url=url.rstrip("/") or "/",
            hot_file=inside_project(root, root / settings.hot_file),
            dev_origin=settings.dev_origin,
            development=development,
            build_directory=settings.build_directory,
            manifest_filename=settings.manifest_filename,
        )
