from pathlib import Path
from runpy import run_path
from setuptools import setup
from setuptools.command.build_py import build_py


class BuildPy(build_py):
    """
    Build the Python modules and release resources for distribution.

    The templates follow the installed framework's built-in section registry.
    """

    @staticmethod
    def _templates() -> list[Path]:
        """
        Select the stock configuration sources declared by the framework registry.

        Returns
        -------
        list[pathlib.Path]
            Relative sources for built-in configuration templates.
        """
        registry = run_path("orionis/foundation/core_config.py")
        names = sorted(registry["CORE_CONFIG_SECTIONS"])
        return [Path("config") / f"{name}.py" for name in names]

    def get_source_files(self) -> list[str]:
        """
        Include the registered templates when producing source distributions.

        Returns
        -------
        list[str]
            Python sources and the stock templates used to build a wheel.
        """
        return [*super().get_source_files(), *(str(p) for p in self._templates())]

    def run(self) -> None:
        """
        Build Python modules and include the framework's project manifest.

        Returns
        -------
        None
            Populate the build directory with modules and the canonical manifest.
        """
        super().run()
        if self.editable_mode:
            return
        self.copy_file(
            str(Path(__file__).resolve().with_name("pyproject.toml")),
            str(Path(self.build_lib) / "orionis" / "pyproject.toml"),
        )
        templates = Path(self.build_lib) / "orionis" / "console" / "templates"
        destination = templates / "config"
        self.mkpath(str(destination))
        for template in self._templates():
            self.copy_file(str(template), str(destination / f"{template.stem}.stub"))


setup(cmdclass={"build_py": BuildPy})
