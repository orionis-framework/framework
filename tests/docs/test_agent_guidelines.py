# ruff: noqa: PT009, PT027, S603
# Use native unittest assertions and run the active interpreter without a shell.
"""
Verify the bundled guides and manuals and their read-only entry point.

Exercise the CLI separately from the public API checks.
"""

import ast
import re
import subprocess
import sys
import unittest
from contextlib import redirect_stderr
from importlib import import_module
from importlib.metadata import version
from importlib.resources import files
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from markdown import markdown
from orionis.guidelines import __main__ as reader
from orionis.guidelines.search import HISTORICAL_DOCS, find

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
    """
    Keep the checkout entry points and the installed reading contract in sync.

    Check navigation, API evidence and isolated command behavior.
    """

    def testSourceMapCoversEveryComponentInBothLanguages(self) -> None:
        """Verify the starting files and manual names listed in the task map.

        Returns
        -------
        None
            Report outdated paths or missing components.
        """
        text = files(_PACKAGE).joinpath(_INDEX).read_text(encoding="utf-8")
        rows = re.findall(
            r"\| \[(\w+)\]\(\.\./\1/docs/llms\.txt\) "
            r"\| `([\w./]+)` \| `([\w-]+)` \|",
            text,
        )
        self.assertEqual(
            {module for module, _, _ in rows},
            {path.parents[1].name for path in _SOURCE_PACKAGE.glob("*/docs/llms.txt")},
        )
        for module, source, topic in rows:
            with self.subTest(module=module, topic=topic):
                root = _SOURCE_PACKAGE / module
                self.assertTrue((root / source).exists(), source)
                for language in ("en", "es"):
                    self.assertTrue(
                        (root / "docs" / language / f"{topic}.md").is_file(),
                    )

    def testAgentSummariesCoverCurrentTopicsInBothLanguages(self) -> None:
        """
        Check the component identity, localized coverage and archive boundaries.

        Returns
        -------
        None
            Flag missing summaries, orphaned topics and obsolete guidance.
        """
        self.assertLessEqual(HISTORICAL_DOCS, component_documents())
        for docs in _SOURCE_PACKAGE.glob("*/docs"):
            with self.subTest(module=docs.parent.name):
                text = (docs / "llms.txt").read_text(encoding="utf-8")
                self.assertTrue(text.startswith(f"# orionis.{docs.parent.name}\n"))
                links = set(re.findall(r"\]\(([^)#]+)", text))
                topics = {
                    path.relative_to(docs).as_posix()
                    for lang in ("en", "es")
                    for path in (docs / lang).rglob("*.md")
                    if path.relative_to(_SOURCE_PACKAGE).as_posix()
                    not in HISTORICAL_DOCS
                }
                self.assertIn("en/README.md", topics)
                self.assertLessEqual(topics, links)
                self.assertSetEqual(
                    {path[3:] for path in topics if path.startswith("en/")},
                    {path[3:] for path in topics if path.startswith("es/")},
                )

    def testSummaryImportsResolveAgainstThePublicAPI(self) -> None:
        """
        Parse Python samples and verify Orionis imports without running examples.

        Returns
        -------
        None
            Report invalid syntax, stale exports and misspelled import paths.
        """
        sample = re.compile(r"^```python\n(.*?)^```", re.MULTILINE | re.DOTALL)
        for summary in _SOURCE_PACKAGE.glob("*/docs/llms.txt"):
            text = summary.read_text(encoding="utf-8")
            for block in sample.finditer(text):
                line = text.count("\n", 0, block.start()) + 1
                with self.subTest(summary=summary, line=line):
                    tree = ast.parse(block[1], filename=str(summary))
                    self._checkImports(tree)

    def _checkImports(self, tree: ast.Module) -> None:
        """
        Resolve Orionis symbols referenced by a parsed sample.

        Parameters
        ----------
        tree : ast.Module
            Syntax tree of a single Python block.

        Returns
        -------
        None
            Check explicit exports where the package declares them.
        """
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.partition(".")[0] == "orionis":
                        import_module(alias.name)
            if not isinstance(node, ast.ImportFrom) or not node.module:
                continue
            if node.module.partition(".")[0] != "orionis":
                continue
            module = import_module(node.module)
            for alias in node.names:
                self.assertTrue(hasattr(module, alias.name), alias.name)
                if hasattr(module, "__all__"):
                    self.assertIn(alias.name, module.__all__)

    def testSearchOmitsHistoricalDesignsAndAudits(self) -> None:
        """
        Exclude old proposals from lookups while retaining direct access.

        Returns
        -------
        None
            Verify that a historical title cannot become current guidance.
        """
        for path in HISTORICAL_DOCS:
            with self.subTest(path=path):
                module, _, language, _ = path.split("/", 3)
                original = (_SOURCE_PACKAGE / path).read_text(encoding="utf-8")
                heading = original.splitlines()[0]
                self.assertNotIn(
                    path,
                    find(files("orionis"), heading, module, language),
                )
                self.assertIn(heading, read_guide(path).stdout.decode())

    def testQualifiedSearchFindsRealMethodSignaturesWithoutBooting(self) -> None:
        """
        Match synchronous, asynchronous and awaitable-returning declarations.

        Returns
        -------
        None
            Check the owner, file, exact definition line and return annotation.
        """
        for module, symbol, path, declaration, annotation in (
            ("support", "Route.get", "facades/router.pyi", "def get(", "FluentRoute"),
            (
                "support",
                "Queue.dispatch",
                "facades/queue.pyi",
                "def dispatch(",
                "PendingDispatch",
            ),
            (
                "support",
                "Inertia.render",
                "facades/inertia.pyi",
                "async def render(",
                "Response",
            ),
            ("environment", "Env.get", "facade.py", "def get(", "Any"),
            ("schemas", "Schema.validate", "validator.py", "async def validate[", "S"),
        ):
            with self.subTest(symbol=symbol):
                result = read_guide("--find", symbol, "--module", module)
                self.assertEqual(result.returncode, 0, result.stderr)
                hits = result.stdout.decode().partition("\n\n")[2].splitlines()
                self.assertLessEqual(len(hits), 6)
                source = hits[-1]
                self.assertIn(f"Source | {module}/{path}:", source)
                self.assertIn(f" | {symbol} | ", source)
                self.assertIn(f" | {declaration}", source)
                self.assertIn(f" -> {annotation}", source)
                line = int(source.partition(":")[2].split()[0])
                original = (_SOURCE_PACKAGE / module / path).read_text(encoding="utf-8")
                self.assertIn(declaration, original.splitlines()[line - 1])

    def testQualifiedSearchRejectsGuessesAndSkipsExecutableCode(self) -> None:
        """
        Distinguish methods from mentions, unrelated classes and nested functions.

        Returns
        -------
        None
            Check spelling, result bounds and static-only inspection.
        """
        with TemporaryDirectory() as directory:
            root = Path(directory)
            component = root / "demo"
            (component / "docs" / "en").mkdir(parents=True)
            (component / "broken.py").write_text(
                "class Page: def show(",
                encoding="utf-8",
            )
            (component / "sample.py").write_text(
                "raise RuntimeError('Do not import')\n"
                "# Page.fake()\n"
                "class Other:\n    def fake(self): ...\n"
                "class Page:\n    def show(self, label='" + "x" * 1000 + "'):\n"
                "        def fake(): ...\n        return 'private body'\n",
                encoding="utf-8",
            )
            result = find(root, "Page.show", "demo", "en")
            self.assertIn("demo/sample.py:6", result)
            self.assertIn("def show(", result)
            self.assertNotIn("private body", result)
            self.assertTrue(result.endswith("…"))
            self.assertLess(len(result), 500)
            self.assertNotIn("def fake", find(root, "Page.fake", "demo", "en"))
            self.assertIn("No matches", find(root, "Page.Show", "demo", "en"))
            self.assertIn("INDEX.md", find(root, "Page.show", "typo", "en"))
        missing = read_guide("--find", "Route.inventedOperation", "--module", "support")
        self.assertIn(b"No matches", missing.stdout)

    def testSearchLocatesManualAndCodeWithoutBooting(self) -> None:
        """Resolve a dispatch option to exact line numbers in the selected module.

        Returns
        -------
        None
            Fail on inaccurate locations or excessive output.
        """
        result = read_guide("--find", "unique_id", "--module", "queues", "--lang", "es")
        self.assertEqual(result.returncode, 0, result.stderr)
        header, _, hits = result.stdout.decode().partition("\n\n")
        self.assertEqual(header, f"Orionis {version('orionis')} | {files('orionis')}")
        self.assertIn("queues/docs/es/jobs-and-dispatch.md:", hits)
        self.assertIn("queues/manager.py:", hits)
        self.assertNotIn("/en/", hits)
        self.assertLessEqual(len(hits.splitlines()), 6)
        for path, line in re.findall(r"(queues/[\w./-]+):(\d+)", hits):
            original = (_SOURCE_PACKAGE / path).read_text(encoding="utf-8")
            self.assertIn("unique_id", original.splitlines()[int(line) - 1])

    def testSearchDiscoversComponentsAndTreatsFlagsLiterally(self) -> None:
        """Find a flag across English manuals without scanning component sources.

        Returns
        -------
        None
            Verify the selected language, result limit and no-match response.
        """
        result = read_guide("--find=--hot")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"vite/docs/en/README.md:", result.stdout)
        self.assertNotIn(b"Source |", result.stdout)
        self.assertNotIn(b"/es/", result.stdout)
        common = read_guide("--find", "the")
        self.assertEqual(common.returncode, 0, common.stderr)
        self.assertEqual(len(common.stdout.partition(b"\n\n")[2].splitlines()), 5)
        missing = read_guide("--find", "[not-a-regex.*")
        self.assertEqual(missing.returncode, 0, missing.stderr)
        self.assertIn(b"No matches", missing.stdout)

    def testReaderLimitsTheSelectedLines(self) -> None:
        """Preserve inclusive one-based line numbers, blank lines and UTF-8 text.

        Returns
        -------
        None
            Verify the exact passage and the original resource header.
        """
        name = "http/docs/es/routing.md"
        result = read_guide(name, "--lines", "1:3")
        self.assertEqual(result.returncode, 0, result.stderr)
        resource = files("orionis").joinpath(*name.split("/"))
        lines = resource.read_text(encoding="utf-8").splitlines()
        self.assertEqual(
            result.stdout.decode(),
            f"Orionis {version('orionis')} | {resource}\n\n"
            f"1 {lines[0]}\n2 {lines[1]}\n3 {lines[2]}\n",
        )

    def testReaderRejectsAmbiguousOrUnboundedQueries(self) -> None:
        """Reject invalid combinations, unsafe selectors and excessive ranges.

        Returns
        -------
        None
            Require a concise usage error before any resource content is printed.
        """
        for options in (
            ("--find", "  "),
            ("--find", "a" * 97),
            ("--find", "x", "--module", "../http"),
            ("--find", "x", "--lang", "../es"),
            ("--find", "x", "--lines", "1:2"),
            ("--find", "x", _INDEX),
            ("--module", "http"),
            ("--lines", "0:1"),
            ("--lines", "1:1٢"),
            ("--lines", "2:1"),
            ("--lines", "1:81"),
            ("--lines", "999999:999999"),
            ("--lines", "-1:1"),
        ):
            with self.subTest(options=options):
                result = read_guide(*options)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"Traceback", result.stderr)

    def testSearchSkipsRedirectsAndBoundsLongSnippets(self) -> None:
        """Keep linked files outside search results and limit long table rows.

        Returns
        -------
        None
            Check the same containment rule for direct and selective reads.
        """
        with TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "demo" / "docs" / "en"
            docs.mkdir(parents=True)
            (docs / "topic.md").write_text(
                "# Long row\n" + "a" * 5000 + "lookup" + "b" * 5000,
                encoding="utf-8",
            )
            excerpt = find(root, "lookup", "demo", "en")
            self.assertIn("lookup", excerpt)
            self.assertLess(len(excerpt), 300)
            outside = root / "private.txt"
            outside.write_text("lookup private", encoding="utf-8")
            try:
                (docs / "link.md").symlink_to(outside)
            except OSError:
                self.skipTest("Creating symbolic links is unavailable on this system.")
            self.assertEqual(find(root, "lookup", "demo", "en"), excerpt)
            with (
                patch.object(reader, "files", return_value=root),
                patch.object(
                    sys,
                    "argv",
                    ["orionis.guidelines", "demo/docs/en/link.md"],
                ),
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit),
            ):
                reader.main()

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
                    and not target.scheme
                    and not target.netloc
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
        """
        Keep the root entry points anchored in the checkout.

        Returns
        -------
        None
            No return value.
        """
        agents = (_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        claude = (_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("orionis/guidelines/INDEX.md", agents)
        copilot = (_ROOT / ".github/copilot-instructions.md").read_text(
            encoding="utf-8",
        )
        self.assertIn("../AGENTS.md", copilot)
        for content in (agents, copilot):
            self.assertIn("uv run --no-sync python -B -m orionis.guidelines", content)
            self.assertIn("--find Route.get --module support", content)
        summary = (_ROOT / "llms.txt").read_text(encoding="utf-8")
        for guide in (_SOURCE_PACKAGE / "guidelines").glob("*.md"):
            self.assertIn(f"(orionis/guidelines/{guide.name})", summary)
        for path in re.findall(r"\]\(([^)]+)\)", summary):
            self.assertTrue((_ROOT / path).is_file(), path)
        setup = read_guide("AGENT_SETUP.md")
        self.assertEqual(setup.returncode, 0, setup.stderr)
        self.assertIn(
            b"uv run --no-sync python -I -B -m orionis.guidelines",
            setup.stdout,
        )
        self.assertIn(b".github/copilot-instructions.md", setup.stdout)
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
