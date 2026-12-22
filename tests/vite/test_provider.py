# ruff: noqa: PT009
# Keep assertions compatible with the standard unittest runner.
"""Verify the Python provider in a disposable Orionis application."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


class ProviderTest(unittest.TestCase):
    """
    Exercise the real Reactor command and Jinja service bindings.

    Attributes
    ----------
    root : pathlib.Path
        Temporary application directory.
    env : dict[str, str]
        Environment passed to the application processes.
    """

    def setUp(self) -> None:
        """
        Create an isolated application with the Vite provider enabled.

        Returns
        -------
        None
            Prepare the bootstrap files and environment for child processes.
        """
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        fixtures = Path(__file__).resolve().parent
        shutil.copytree(
            fixtures / "bootstrap",
            self.root / "bootstrap",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copyfile(fixtures / "_templates.py", self.root / "_templates.py")
        (self.root / "reactor").write_text(
            "from orionis.console.cli import main\nraise SystemExit(main())\n",
            encoding="utf-8",
        )
        package = Path(__file__).resolve().parents[2]
        self.env = {
            **os.environ,
            "PYTHONPATH": os.pathsep.join([str(self.root), str(package)]),
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PUBLIC_PATH": "custom/public",
            "PUBLIC_URL": "/media",
            "APP_ENV": "TESTING",
        }

    def _invoke(self, *arguments: str) -> str:
        """
        Run a trusted Python fixture inside the temporary application.

        Parameters
        ----------
        *arguments : str
            Script path and arguments supplied by the test.

        Returns
        -------
        str
            Standard output after verifying a successful exit.
        """
        result = subprocess.run(  # noqa: S603 - fixed test scripts, no shell
            [sys.executable, "-B", *arguments],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=45,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def testRealReactorPathsAndScopedJinjaHelper(self) -> None:
        """
        Verify default and custom paths through Reactor and scoped Jinja calls.

        Returns
        -------
        None
            Check the path contract and render templates in a fresh interpreter.
        """
        expected = {
            "root": str(self.root),
            "publicPath": str(self.root / "custom/public"),
            "publicUrl": "/media",
            "hotFile": str(self.root / "storage/framework/vite.hot"),
            "buildDirectory": "build",
            "manifestFilename": ".vite/manifest.json",
        }
        command = ("reactor", "vite:paths", "--json")
        self.assertEqual(json.loads(self._invoke(*command)), expected)

        config = self.root / "config"
        config.mkdir(exist_ok=True)
        (config / "vite.py").write_text(
            textwrap.dedent('''
                from dataclasses import dataclass
                from orionis.vite import ViteConfig

                @dataclass(frozen=True, kw_only=True)
                class BootstrapVite(ViteConfig):
                    """Override asset locations in the test application."""

                    build_directory: str = 'nested/frontend'
                    hot_file: str = 'storage/dev/vite.hot'
                    manifest_filename: str = 'metadata/assets.json'
            '''),
            encoding="utf-8",
        )
        self.env["PUBLIC_URL"] = "https://cdn.example.test/media&tenant"
        expected.update(
            publicUrl=self.env["PUBLIC_URL"],
            hotFile=str(self.root / "storage/dev/vite.hot"),
            buildDirectory="nested/frontend",
            manifestFilename="metadata/assets.json",
        )
        self.assertEqual(json.loads(self._invoke(*command)), expected)
        self._invoke("_templates.py")
