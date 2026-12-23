"""Check navigation between packaged component manuals."""

import posixpath
import re
import unittest
from importlib.resources import files
from urllib.parse import unquote, urlsplit

from markdown import markdown

from tests.docs.test_agent_guidelines import component_documents


class TestComponentLinks(unittest.TestCase):
    """Keep component links usable from installed distributions."""

    def testLocalLinksResolveToBundledDocuments(self) -> None:
        """Resolve manual links against the package's case-sensitive inventory.

        Returns
        -------
        None
            Report missing documents with the source and relative link.
        """
        package = files("orionis")
        documents = component_documents()
        for source in sorted(documents):
            with self.subTest(source=source):
                resource = package.joinpath(*source.split("/"))
                html = markdown(
                    resource.read_text(encoding="utf-8"),
                    extensions=["fenced_code", "tables"],
                )
                for link in re.findall(r'<a\b[^>]*\bhref="([^"]+)"', html):
                    url = urlsplit(link)
                    if url.scheme or url.netloc:
                        continue
                    path = unquote(url.path)
                    if (
                        not path.endswith(".md")
                        and posixpath.basename(path) != "llms.txt"
                    ):
                        continue
                    target = posixpath.normpath(
                        posixpath.join(posixpath.dirname(source), path),
                    )
                    if target not in documents:
                        self.fail(f"{source} links to missing document {link!r}")
