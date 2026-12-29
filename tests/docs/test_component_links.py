"""Check navigation between packaged component manuals."""

import posixpath
import re
import unittest
from importlib.resources import files
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown import markdown

from orionis.guidelines.search import HISTORICAL_DOCS
from tests.docs.test_agent_guidelines import component_documents


class TestComponentLinks(unittest.TestCase):
    """Keep component links usable from installed distributions."""

    def testComponentIndexesCoverBothLanguages(self) -> None:
        """
        Verify the entry points shared by all component manuals.

        Returns
        -------
        None
            Require both localized guides, their indexes and the agent summary.
        """
        documents = component_documents()
        components = {path.split("/", 1)[0] for path in documents}
        entries = (
            "README.md",
            "README.es.md",
            "en/README.md",
            "es/README.md",
            "llms.txt",
        )
        required = {
            f"{component}/docs/{entry}" for component in components for entry in entries
        }
        if missing := required - documents:
            self.fail("Missing component indexes: " + ", ".join(sorted(missing)))

    def testLocalLinksResolveToBundledDocuments(self) -> None:
        """
        Resolve manual links against the package's case-sensitive inventory.

        Returns
        -------
        None
            Report missing documents with the source and relative link.
        """
        package = files("orionis")
        documents = component_documents()
        root = Path(__file__).resolve().parents[2] / "orionis"
        inventory = documents | {
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.suffix in {".py", ".pyi", ".svg"} and path.is_file()
        }
        repository = root.parent
        for source in sorted(documents):
            with self.subTest(source=source):
                resource = package.joinpath(*source.split("/"))
                text = resource.read_text(encoding="utf-8")
                if re.search(r"orionis-framework/framework/(?:blob|tree)/v\d+\.", text):
                    self.fail(f"{source} hardcodes a framework release")
                html = markdown(
                    text,
                    extensions=["fenced_code", "tables"],
                )
                for link in re.findall(r'<a\b[^>]*\bhref="([^"]+)"', html):
                    url = urlsplit(link)
                    if url.scheme or url.netloc:
                        continue
                    path = unquote(url.path)
                    if not path:
                        continue
                    target = posixpath.normpath(
                        posixpath.join(posixpath.dirname(source), path),
                    )
                    if target.startswith("../"):
                        self._checkRepositoryLink(repository, source, target)
                    elif target not in inventory:
                        self.fail(f"{source} links to missing resource {link!r}")

    def _checkRepositoryLink(self, root: Path, source: str, target: str) -> None:
        """
        Check the case of paths that become release links during packaging.

        Parameters
        ----------
        root : pathlib.Path
            Repository root.
        source : str
            Package-relative document.
        target : str
            Normalized path relative to the package.

        Returns
        -------
        None
            Require an existing public file inside the checkout.
        """
        path = root
        parts = target.removeprefix("../").split("/")
        if {"..", "real_database"} & set(parts):
            self.fail(f"{source} links outside the public checkout: {target}")
        for part in parts:
            if part not in {entry.name for entry in path.iterdir()}:
                self.fail(f"{source} links to missing path {target!r}")
            path /= part
        if not path.is_file():
            self.fail(f"{source} links to missing file {target!r}")

    def testPythonExamplesCompile(self) -> None:
        """
        Compile Python fences in active manuals without executing them.

        Returns
        -------
        None
            Identify the source and position of any invalid script.
        """
        package = files("orionis")
        for source in sorted(component_documents() - HISTORICAL_DOCS):
            text = package.joinpath(*source.split("/")).read_text(encoding="utf-8")
            for match in re.finditer(
                r"^```python *\n(.*?)^```",
                text,
                re.MULTILINE | re.DOTALL,
            ):
                line = text.count("\n", 0, match.start()) + 2
                with self.subTest(source=source, line=line):
                    compile(match[1], source, "exec", dont_inherit=True)
