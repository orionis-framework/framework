"""Resolve the filesystem paths and URLs shared with the Vite plugin."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from orionis.foundation.config.validation import validate_http_origin
from orionis.foundation.config.vite import ViteConfig
from orionis.foundation.config.vite.validation import is_relative_path
from orionis.foundation.contracts.application import IApplication  # noqa: TC001
from orionis.vite.assets.files import inside_project


def local_development(app: IApplication) -> bool:
    """Restrict local frontend tools to debug-enabled development.

    Parameters
    ----------
    app : orionis.IApplication
        Application serving Jinja or Inertia assets.

    Returns
    -------
    bool
        Whether the application allows a local development server.
    """
    env = app.config("app.env")
    return (
        str(getattr(env, "value", env)).casefold() == "development"
        and app.isDebug()
        and not app.isProduction()
    )


def _public_url(value: str) -> str:
    """Validate the public disk prefix before handing it to Vite.

    Parameters
    ----------
    value : str
        Root-relative browser path or HTTP(S) CDN base.

    Returns
    -------
    str
        Browser base without a trailing slash, except for the root.

    Raises
    ------
    ValueError
        If the prefix contains an ambiguous path or invalid origin.
    """
    message = "The public disk URL must be a path or an HTTP(S) base URL."
    if (
        not isinstance(value, str)
        or not value.isprintable()
        or value.startswith("//")
        or any(char.isspace() or char in "?#\\" for char in value)
    ):
        raise ValueError(message)
    parts = urlsplit(value)
    path = parts.path.strip("/")
    if path and not is_relative_path(path):
        raise ValueError(message)
    if parts.scheme or parts.netloc:
        validate_http_origin(f"{parts.scheme}://{parts.netloc}")
        return value.rstrip("/")
    return "/" + path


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

    def __post_init__(self) -> None:
        """Separate the private marker from trusted browser output.

        Returns
        -------
        None
            Check path boundaries and normalize the browser prefix once.

        Raises
        ------
        ValueError
            If a path or URL could redirect reads or expose the marker.
        """
        inside_project(self.root, self.public_path)
        inside_project(self.root, self.hot_file)
        if self.hot_file.is_relative_to(self.public_path):
            message = "Keep the Vite development marker outside the public disk."
            raise ValueError(message)
        if not is_relative_path(self.build_directory) or not is_relative_path(
            self.manifest_filename,
        ):
            message = "Vite build and manifest paths must be relative POSIX paths."
            raise ValueError(message)
        if self.dev_origin is not None:
            validate_http_origin(self.dev_origin)
        object.__setattr__(self, "public_url", _public_url(self.public_url))

    def asDict(self) -> dict[str, str]:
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
        options = app.config("vite")
        if options is not None and not isinstance(options, Mapping):
            message = "vite must be a mapping."
            raise TypeError(message)
        settings = ViteConfig(**(options or {}))
        super().__init__(
            root=root,
            public_path=root / disk.get("path", "storage/app/public"),
            public_url=disk.get("url", "/static"),
            hot_file=root / settings.hot_file,
            dev_origin=settings.dev_origin,
            development=local_development(app),
            build_directory=settings.build_directory,
            manifest_filename=settings.manifest_filename,
        )
