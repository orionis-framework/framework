"""Build Orionis distributions from the framework and its stock configuration."""

import tomllib
from contextlib import ExitStack
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory, mkdtemp
from typing import cast, override
from setuptools import setup
from setuptools.command.bdist_wheel import bdist_wheel
from setuptools.command.build_py import build_py
from setuptools.command.install_lib import install_lib
from setuptools.command.sdist import sdist

_PROJECT = Path("pyproject.toml")
"""
Identify the project metadata shared by release resources and documentation.
"""


def _templates() -> list[Path]:
    """Select the configuration sources declared by the framework registry.

    Returns
    -------
    list[pathlib.Path]
        Relative sources for built-in configuration templates.
    """
    registry = run_path("orionis/foundation/core_config.py")
    names = sorted(registry["CORE_CONFIG_SECTIONS"])
    sources = [Path("config") / f"{name}.py" for name in names]
    for source in sources:
        if not source.is_file():
            msg = f"Missing registered configuration template: {source}"
            raise FileNotFoundError(msg)
    return sources


def _prepare_manuals(package: Path, version: str) -> None:
    """
    Link repository-only files to the release tag in staged manuals.

    Parameters
    ----------
    package : pathlib.Path
        Orionis package in the source archive or wheel staging tree.
    version : str
        Distribution version selected by the build backend.

    Returns
    -------
    None
        Preserve package-local links and leave checkout files untouched.
    """
    with _PROJECT.open("rb") as stream:
        repository = tomllib.load(stream)["project"]["urls"]["Repository"]
    prefix = f"]({repository.rstrip('/')}/blob/v{version}/".encode()
    # Setuptools can hard-link the sdist to the checkout. Replace only staged
    # directory entries and preserve the bytes of all unaffected resources.
    with TemporaryDirectory(dir=package.parent) as directory:
        staged = Path(directory) / "manual"
        for path in package.glob("*/docs/**/*"):
            if path.suffix != ".md" and path.name != "llms.txt":
                continue
            depth = len(path.parent.relative_to(package.parent).parts)
            relative = b"](" + b"../" * depth
            data = path.read_bytes()
            if relative in data:
                staged.write_bytes(data.replace(relative, prefix))
                staged.replace(path)


def _prepare_release(directory: Path, version: str) -> None:
    """
    Generate release-specific resources in a staging directory.

    Parameters
    ----------
    directory : pathlib.Path
        Source archive or wheel staging directory.
    version : str
        Distribution version.

    Returns
    -------
    None
        Prepare documentation and signature indexes for distribution.
    """
    package = directory / "orionis"
    _prepare_manuals(package, version)
    catalog = run_path("orionis/guidelines/catalog.py")
    catalog["build_catalog"](package, version)


def _operation_files(directory: Path) -> list[Path]:
    """
    List signature indexes expected from a built package.

    Parameters
    ----------
    directory : pathlib.Path
        Wheel staging directory.

    Returns
    -------
    list of pathlib.Path
        Paths declared by the checkout's public facades.
    """
    package = directory / "orionis"
    catalog = run_path("orionis/guidelines/catalog.py")
    # A --skip-build installation uses a fresh command instance. Recompute
    # the expected names from source, excluding undeclared stale build files.
    output = package / "guidelines" / "operations"
    return [output / f"{owner}.json" for owner in catalog["exports"](Path("orionis"))]


class SourceDistribution(sdist):
    """Include only registered configuration files in the source archive."""

    @override
    def make_release_tree(self, base_dir: str, files: list[str]) -> None:
        """Add the stock configuration sources after manifest selection.

        Parameters
        ----------
        base_dir : str
            Staging directory for the source distribution.
        files : list[str]
            Files selected by the package manifest.

        Returns
        -------
        None
            Prepare the inputs for a wheel build from the source archive.
        """
        super().make_release_tree(base_dir, [*files, *map(str, _templates())])
        _prepare_release(Path(base_dir), self.distribution.get_version())


class BuildPy(build_py):
    """
    Build the Python modules and release resources for distribution.

    The templates follow the installed framework's built-in section registry.
    """

    def _release_files(self) -> dict[Path, Path]:
        """Map release-only sources to their destinations in the package.

        Returns
        -------
        dict[pathlib.Path, pathlib.Path]
            The project manifest and generated configuration template paths.
        """
        package = Path(self.build_lib) / "orionis"
        templates = package / "console" / "templates" / "config"
        return {
            _PROJECT: package / _PROJECT.name,
            **{path: templates / f"{path.stem}.stub" for path in _templates()},
        }

    @override
    def get_outputs(self, include_bytecode: bool = True) -> list[str]:
        """List the modules, package data and generated release files.

        Parameters
        ----------
        include_bytecode : bool, optional
            Include bytecode generated by the standard Python build command.

        Returns
        -------
        list[str]
            Files available for installation from the build directory.
        """
        outputs = super().get_outputs(include_bytecode)
        if not self.editable_mode:
            outputs.extend(map(str, self._release_files().values()))
            outputs.extend(map(str, _operation_files(Path(self.build_lib))))
        return outputs

    def run(self) -> None:
        """
        Build Python modules and include the framework's project manifest.

        Returns
        -------
        None
            Populate the build directory with modules and the canonical manifest.
        """
        # A previous checkout can leave newer timestamps in build/lib.
        if not self.editable_mode:
            self.force = True
        super().run()
        if self.editable_mode:
            return
        for source, destination in self._release_files().items():
            self.mkpath(str(destination.parent))
            self.copy_file(str(source), str(destination))
        _prepare_release(Path(self.build_lib), self.distribution.get_version())


class InstallLib(install_lib):
    """Install only the files produced by the framework's Python build."""

    def install(self) -> list[str]:
        """Copy declared outputs from the configured build directory.

        Returns
        -------
        list[str]
            Paths installed into the distribution's library directory.
        """
        builder = cast("BuildPy", self.get_finalized_command("build_py"))
        installed = []
        for output in builder.get_outputs(include_bytecode=False):
            relative = Path(output).relative_to(builder.build_lib)
            destination = Path(self.install_dir) / relative
            self.mkpath(str(destination.parent))
            self.copy_file(str(Path(self.build_dir) / relative), str(destination))
            installed.append(str(destination))
        return installed


class BuildWheel(bdist_wheel):
    """Stage each wheel independently of other files in the build directory."""

    def run(self) -> None:
        """Keep files from earlier builds out of the wheel.

        Returns
        -------
        None
            Write the wheel to the configured distribution directory.
        """
        staging = Path(cast("str", self.bdist_dir))
        with ExitStack() as cleanup:
            if staging.is_dir() and not self.keep_temp:
                self.bdist_dir = cleanup.enter_context(
                    TemporaryDirectory(prefix="orionis-wheel-", dir=staging),
                )
            elif staging.is_dir() and any(staging.iterdir()):
                self.bdist_dir = mkdtemp(prefix="orionis-wheel-", dir=staging)
            super().run()


setup(
    cmdclass={
        "sdist": SourceDistribution,
        "build_py": BuildPy,
        "install_lib": InstallLib,
        "bdist_wheel": BuildWheel,
    },
)
