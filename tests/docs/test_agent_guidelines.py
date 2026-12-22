# ruff: noqa: PT009, PT027, S603
# Use native unittest assertions and run the active interpreter without a shell.
"""Verify the bundled guides and manuals and their read-only entry point."""

import re
import subprocess
import sys
import unittest
from contextlib import redirect_stderr
from importlib.metadata import version
from importlib.resources import files
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from markdown import markdown
from orionis.guidelines import __main__ as reader

_ROOT = Path(__file__).resolve().parents[2]
_SOURCE_PACKAGE = _ROOT / "orionis"
_PACKAGE = "orionis.guidelines"
_INDEX = "INDEX.md"
_MANIFEST_PROBE = """
import sys
from pathlib import Path
from setuptools import Distribution
from setuptools.command.egg_info import FileList, manifest_maker

manifest = manifest_maker(Distribution())
manifest.template = sys.argv[1]
manifest.filelist = FileList()
manifest.read_template()
for path in manifest.filelist.files:
    print(Path(path).as_posix())
"""
_READER_PROBE = """
import sys
from pathlib import Path
from runpy import run_module

sys.path.insert(0, sys.argv.pop(1))

def guard(event, args):
    if event == "open" and isinstance(args[0], str):
        name = Path(args[0]).name
        if name == ".env" or name.startswith(".env."):
            raise AssertionError("The guide reader tried to open application settings")
    if event in {"socket.connect", "socket.bind", "subprocess.Popen"}:
        raise AssertionError(f"Unexpected side effect: {event}")

sys.addaudithook(guard)
try:
    run_module("orionis.guidelines", run_name="__main__", alter_sys=True)
finally:
    for name in (
        "orionis.console", "orionis.foundation", "orionis.database", "orionis.http",
        "dotenv",
    ):
        if name in sys.modules:
            raise AssertionError(f"Unexpected reader import: {name}")
"""


def component_documents() -> set[str]:
    """Collect the checkout's distributable docs paths relative to the package.

    Returns
    -------
    set[str]
        Package-relative paths of distributable Markdown and llms.txt files.
    """
    return {
        resource.relative_to(_SOURCE_PACKAGE).as_posix()
        for docs in _SOURCE_PACKAGE.glob("*/docs")
        if docs.is_dir()
        for resource in docs.rglob("*")
        if resource.is_file()
        and (resource.suffix == ".md" or resource.name == "llms.txt")
    }


def read_guide(*arguments: str) -> subprocess.CompletedProcess[bytes]:
    """Run the checkout's module in an empty application directory.

    Parameters
    ----------
    *arguments : str
        Document selection passed to the guide reader.

    Returns
    -------
    subprocess.CompletedProcess[bytes]
        Exit status and the original output streams, including their encoding.
    """
    with TemporaryDirectory() as directory:
        return subprocess.run(
            [sys.executable, "-I", "-B", "-c", _READER_PROBE, str(_ROOT), *arguments],
            cwd=directory,
            capture_output=True,
            timeout=30,
            check=False,
        )


class TestAgentGuidelines(unittest.TestCase):
    """Keep the checkout entry points and the installed reading contract in sync."""

    def testGuidesAreReadableLinkedResources(self) -> None:
        """Check UTF-8 guides, relative links and explicit core source references.

        Returns
        -------
        None
            No return value.
        """
        guides = {
            resource.name: resource.read_text(encoding="utf-8")
            for resource in files(_PACKAGE).iterdir()
            if resource.is_file() and resource.name.endswith(".md")
        }
        component_links = {f"../{document}" for document in component_documents()}
        component_indexes = {
            f"../{resource.relative_to(_SOURCE_PACKAGE).as_posix()}"
            for resource in _SOURCE_PACKAGE.glob("*/docs/llms.txt")
        }
        self.assertTrue(component_indexes)
        self.assertLessEqual({_INDEX, "APPLICATION.md", "CORE.md"}, guides.keys())
        for name, content in guides.items():
            with self.subTest(guide=name):
                self.assertTrue(content.strip(), name)
                rendered = markdown(content, extensions=["fenced_code", "tables"])
                targets = {
                    target.path
                    for url in re.findall(r'<a\b[^>]*\bhref="([^"]+)"', rendered)
                    if (target := urlsplit(url)).path
                    and not target.scheme and not target.netloc
                }
                self.assertLessEqual(targets, guides.keys() | component_links)
                if name == _INDEX:
                    self.assertLessEqual(
                        (guides.keys() - {_INDEX}) | component_indexes,
                        targets,
                    )
                for reference in re.findall(
                    r"<code>((?:orionis|tests|\.github)/[\w./-]+\.\w+)</code>",
                    rendered,
                ):
                    self.assertTrue((_ROOT / reference).is_file(), reference)

    def testSetuptoolsManifestSelectsBundledDocumentation(self) -> None:
        """Evaluate the checkout's actual manifest on an isolated resource tree.

        Returns
        -------
        None
            No return value.
        """
        package = Path("orionis", "guidelines")
        expected = {
            (package / guide.name).as_posix()
            for guide in (_ROOT / package).glob("*.md")
        }
        expected.update(f"orionis/{document}" for document in component_documents())
        self.assertIn("orionis/guidelines/INDEX.md", expected)
        excluded = {
            "orionis/http/docs/local.env",
            "orionis/http/default/docs/en/README.md",
            "tests/docs/llms.txt",
        }
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in expected | excluded:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    _MANIFEST_PROBE,
                    str(_ROOT / "MANIFEST.in"),
                ],
                cwd=directory,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertSetEqual(set(result.stdout.splitlines()), expected)

    def testCoreEntryPointsLeadToTheCheckoutIndex(self) -> None:
        """Keep the two root entry points anchored in the checkout.

        Returns
        -------
        None
            No return value.
        """
        agents = (_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        claude = (_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("orionis/guidelines/INDEX.md", agents)
        rendered = markdown(claude, extensions=["fenced_code"])
        prose = re.sub(r"<pre>.*?</pre>", "", rendered, flags=re.DOTALL)
        self.assertRegex(prose, r"(?m)(?:^|<p>)@AGENTS\.md(?:$|</p>)")

    def testReaderPrintsTheSelectedResourceWithProvenance(self) -> None:
        """Read the default index and a named topic through the module entry point.

        Returns
        -------
        None
            No return value.
        """
        for arguments, name in (((), _INDEX), (("CORE.md",), "CORE.md")):
            with self.subTest(guide=name):
                result = read_guide(*arguments)
                self.assertEqual(result.returncode, 0, result.stderr)
                resource = files(_PACKAGE).joinpath(name)
                heading, separator, content = result.stdout.decode("utf-8").partition(
                    "\n\n",
                )
                self.assertEqual(heading, f"Orionis {version('orionis')} | {resource}")
                self.assertTrue(separator)
                self.assertEqual(content, resource.read_text(encoding="utf-8"))

    def testReaderOpensComponentDocsWithoutImportingTheComponent(self) -> None:
        """Read a summary and its nested Spanish documentation as raw resources.

        Returns
        -------
        None
            No return value.
        """
        for name in (
            "http/docs/llms.txt",
            "http/docs/es/outbound-client/README.md",
        ):
            with self.subTest(document=name):
                result = read_guide(name)
                self.assertEqual(result.returncode, 0, result.stderr)
                resource = files("orionis").joinpath(*name.split("/"))
                self.assertEqual(
                    result.stdout.decode("utf-8"),
                    f"Orionis {version('orionis')} | {resource}\n\n"
                    f"{resource.read_text(encoding='utf-8')}",
                )

    def testReaderRejectsMissingAndNonGuidePaths(self) -> None:
        """Refuse missing guides, parent traversal and the reader's own source.

        Returns
        -------
        None
            No return value.
        """
        for name in (
            "MISSING.md",
            "../INDEX.md",
            "__main__.py",
            "http/docs/../__init__.py",
            "http/docs/../../guidelines/INDEX.md",
            "http/default/docs/en/README.md",
            r"http/docs/es\README.md",
        ):
            with self.subTest(guide=name):
                result = read_guide(name)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
                self.assertTrue(result.stderr.strip())
                self.assertNotIn(b"Traceback", result.stderr)

    def testReaderReportsMissingComponentDocWithRelease(self) -> None:
        """Distinguish missing packaged docs from invalid resource paths.

        Returns
        -------
        None
            No return value.
        """
        name = "http/docs/MISSING.md"
        result = read_guide(name)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertIn(
            f"Orionis {version('orionis')} has no document {name!r}".encode(),
            result.stderr,
        )

    def testReaderExplainsResourceDecodingFailures(self) -> None:
        """Exercise an unreadable UTF-8 guide without modifying package files.

        Returns
        -------
        None
            Fail unless the operation raises ``SystemExit``.
        """
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "BROKEN.md").write_bytes(b"\xff")
            diagnostics = StringIO()
            with (
                patch.object(reader, "files", return_value=root),
                patch.object(sys, "argv", ["orionis.guidelines", "BROKEN.md"]),
                redirect_stderr(diagnostics),
                self.assertRaises(SystemExit) as raised,
            ):
                reader.main()
            self.assertNotEqual(raised.exception.code, 0)
            self.assertIn("Cannot read 'BROKEN.md'", diagnostics.getvalue())
