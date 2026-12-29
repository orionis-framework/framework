# ruff: noqa: PT009
# Use framework TestCase assertions for archive contents and build failures.
"""Verify the source and wheel boundaries of the framework distribution."""

import json
import os
import subprocess
import sys
import sysconfig
import tarfile
import time
import tomllib
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from orionis.foundation.core_config import CORE_CONFIG_SECTIONS
from orionis.test import TestCase

_MANUAL = "orionis/http/docs/en/checkout.md"
_LOCAL_LINKS = (
    "[Tests](../../../../tests/http/test_example.py#L22)\n"
    "[Config](../../../../config/app.py)\n"
    "[Implementation](../../config/settings.py)\n"
    "[Guide](README.md#section)\n"
    "[External](https://example.org/reference)\n"
)

_RESOURCES = (
    "orionis/__init__.py",
    "orionis/py.typed",
    "orionis/foundation/core_config.py",
    "orionis/metadata/__init__.py",
    "orionis/metadata/icon.svg",
    "orionis/console/templates/job.stub",
    "orionis/guidelines/INDEX.md",
    "orionis/guidelines/catalog.py",
    "orionis/http/docs/llms.txt",
    "orionis/http/openapi/reference.html",
    "orionis/http/default/assets/openapi.js",
    "orionis/inertia/contracts/inertia.py",
    "orionis/inertia/docs/en/README.md",
    "orionis/inertia/docs/es/README.md",
    "orionis/inertia/http/dispatcher.py",
    "orionis/support/facades/__init__.py",
    "orionis/support/facades/inertia.py",
    "orionis/support/facades/inertia.pyi",
    "orionis/support/facades/router.pyi",
    "orionis/vite/contracts/vite.py",
    "orionis/vite/development/hot.mjs",
)


class TestDistributionContents(TestCase):
    """Exercise the release backend with stale source lists and build files."""

    def _runBuild(self, root: Path, *arguments: str, status: int = 0) -> None:
        """Run a setuptools operation inside the synthetic checkout.

        Parameters
        ----------
        root : pathlib.Path
            Project containing the isolated build inputs.
        *arguments : str
            Python command or setup script arguments.
        status : int, optional
            Expected exit status for this operation.

        Returns
        -------
        None
            Assert the exit status and retain backend output on failure.
        """
        result = subprocess.run(  # noqa: S603 - Run this fixture's setuptools commands.
            # Isolated Windows builds ignore PYTHONUTF8 even when the runner uses it.
            [sys.executable, "-I", "-B", "-X", "utf8", *arguments],
            cwd=root,
            capture_output=True,
            encoding="utf-8",
            timeout=90,
            check=False,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)

    def _checkArchives(self, root: Path, excluded: tuple[str, ...]) -> list[str]:
        """Rebuild the wheel from the source archive and compare both wheels.

        Parameters
        ----------
        root : pathlib.Path
            Checkout containing the original inputs and direct build.
        excluded : tuple[str, ...]
            Local files present in the stale setuptools manifest.

        Returns
        -------
        list[str]
            Expected wheel entries for the prebuilt installation check.
        """
        dist = root / "dist"
        archive = next(dist.glob("*.tar.gz"))
        source = root / "unpacked" / archive.name.removesuffix(".tar.gz")
        with tarfile.open(archive) as package:
            package.extractall(source.parent, filter="data")
        for name in excluded:
            self.assertFalse((source / name).exists(), name)
        self._runBuild(
            source,
            "-c",
            "from setuptools import build_meta; build_meta.build_wheel('dist')",
        )
        expected = {name: name for name in _RESOURCES}
        expected["orionis/pyproject.toml"] = "pyproject.toml"
        for section in CORE_CONFIG_SECTIONS:
            expected[f"orionis/console/templates/config/{section}.stub"] = (
                f"config/{section}.py"
            )
        direct = next(dist.glob("*.whl"))
        with (
            ZipFile(direct) as wheel,
            ZipFile(source / "dist" / direct.name) as rebuilt,
        ):
            self.assertCountEqual(wheel.namelist(), rebuilt.namelist())
            with (root / "pyproject.toml").open("rb") as stream:
                project = tomllib.load(stream)["project"]
            tag = f"{project['urls']['Repository']}/blob/v{project['version']}/"
            links = _LOCAL_LINKS.replace("../../../../", tag).encode()
            self.assertEqual((source / _MANUAL).read_bytes(), links)
            self.assertEqual(wheel.read(_MANUAL), links)
            self.assertEqual(rebuilt.read(_MANUAL), links)
            self.assertEqual((root / _MANUAL).read_bytes(), _LOCAL_LINKS.encode())
            indexes = []
            for owner, method in (("Inertia", "render"), ("Route", "get")):
                index = f"orionis/guidelines/operations/{owner}.json"
                indexes.append(index)
                contents = (source / index).read_bytes()
                self.assertIn(method, json.loads(contents)["methods"])
                self.assertEqual(wheel.read(index), contents)
                self.assertEqual(rebuilt.read(index), contents)
            self.assertCountEqual(
                [p for p in wheel.namelist() if ".dist-info/" not in p],
                [*expected, *indexes, _MANUAL],
            )
            for target, original in expected.items():
                data = (root / original).read_bytes()
                self.assertEqual((source / original).read_bytes(), data, original)
                self.assertEqual(wheel.read(target), data, target)
                self.assertEqual(rebuilt.read(target), data, target)
            metadata = f"{source.name}.dist-info/METADATA"
            self.assertEqual(rebuilt.read(metadata), (source / "PKG-INFO").read_bytes())
            self.assertEqual(wheel.read(metadata), rebuilt.read(metadata))
            return wheel.namelist()

    def testBuildsKeepProjectResourcesAndToolsOutOfBothArchives(self) -> None:
        """Build both formats with the real package configuration and stale inputs.

        Returns
        -------
        None
            Verify archive contents and preservation of local build files.
        """
        checkout = Path(__file__).resolve().parents[2]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (
                "setup.py",
                "MANIFEST.in",
                "pyproject.toml",
                "README.md",
                "LICENCE",
                *_RESOURCES,
                *(f"config/{section}.py" for section in CORE_CONFIG_SECTIONS),
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                copyfile(checkout / name, path)
            (root / _MANUAL).parent.mkdir(parents=True, exist_ok=True)
            (root / _MANUAL).write_bytes(_LOCAL_LINKS.encode())
            project_files = (
                "resources/__init__.py",
                "tools/pydoctor/source.py",
                "tests/inertia/fixtures/v3/reference.json",
                "benchmarks/http_compare/run.py",
                "benchmarks/openapi/run.py",
                "benchmark-results/summary.json",
                "benchmark-report/results.csv",
                "benchmark-artifacts/package.whl",
                ".github/workflows/test.yml",
                ".env",
                ".env.local",
                "uv.lock",
                "orionis.sh",
                "config/private.py",
                "docs/index.html",
                "public/stale.png",
                "orionis/metadata/.env",
                "orionis/__pycache__/obsolete.pyc",
                "orionis/console/templates/config/obsolete.stub",
                "orionis/guidelines/operations/Unknown.json",
            )
            build_files = (
                "build/lib/resources/stale.txt",
                f"build/bdist.{sysconfig.get_platform()}/wheel/tools/stale.txt",
            )
            for name in (*project_files, *build_files):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            metadata = root / "orionis.egg-info"
            metadata.mkdir()
            (metadata / "SOURCES.txt").write_text(
                "\n".join(project_files) + "\n",
                encoding="utf-8",
            )
            skip = ("setup.py", "bdist_wheel", "--skip-build", "--dist-dir=prebuilt")
            staging = (root / build_files[1]).parents[1]
            self._runBuild(root, *skip, f"--bdist-dir={staging}", status=1)
            self.assertEqual(list(staging.iterdir()), [staging / "tools"])
            self.assertTrue((root / build_files[1]).is_file())
            prebuilt = root / "prebuilt"
            self.assertEqual(list(prebuilt.glob("*.whl")), [])
            future = time.time() + 3600
            for name in (
                "orionis/__init__.py",
                "orionis/metadata/icon.svg",
                "orionis/pyproject.toml",
                "orionis/console/templates/config/inertia.stub",
                "orionis/guidelines/operations/Route.json",
            ):
                path = root / "build/lib" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"stale")
                os.utime(path, (future, future))
            self._runBuild(
                root,
                "-c",
                "from setuptools import build_meta\n"
                "build_meta.build_sdist('dist')\n"
                "build_meta.build_wheel('dist')",
            )
            installed = self._checkArchives(root, project_files)
            for name in build_files:
                self.assertTrue((root / name).is_file(), name)
            self._runBuild(root, "setup.py", "build", "--build-base=custom")
            module = root / "custom/lib/orionis/__init__.py"
            module.write_text("# prepared by the custom build\n", encoding="utf-8")
            (root / "setup.cfg").write_text(
                "[build]\nbuild_base = custom\n",
                encoding="utf-8",
            )
            (root / "stage").mkdir()
            self._runBuild(root, *skip, "--bdist-dir=stage", "--keep-temp")
            with ZipFile(next(prebuilt.glob("*.whl"))) as wheel:
                self.assertCountEqual(wheel.namelist(), installed)
                self.assertEqual(wheel.read("orionis/__init__.py"), module.read_bytes())
            self.assertEqual(
                (root / "stage/orionis/__init__.py").read_bytes(),
                module.read_bytes(),
            )
