# ruff: noqa: PT009, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Verify portable bytecode names and cache filename assembly."""

import tempfile
from pathlib import Path
from orionis.test import TestCase
from orionis.view.cache import OrionisBytecodeCache


class _StubBucket:
    """Provide a bytecode bucket double exposing only the cache key."""

    __slots__ = ("key",)

    def __init__(self, key: str) -> None:
        """
        Store the cache key exposed by the bucket double.

        Parameters
        ----------
        key : str
            Cache key associated with the bucket.

        Returns
        -------
        None
            No return value.
        """
        self.key: str = key


class TestOrionisBytecodeCache(TestCase):
    """Test ``OrionisBytecodeCache``."""

    def setUp(self) -> None:
        """
        Create an isolated temporary directory before each test.

        Provides a fresh, writable directory so every test operates on
        its own filesystem state without side effects.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmpdir = tempfile.TemporaryDirectory()
        self.enterContext(self._tmpdir)
        self._cache_dir = self._tmpdir.name

    def _make(self) -> OrionisBytecodeCache:
        """
        Construct an OrionisBytecodeCache backed by the temp directory.

        Returns
        -------
        OrionisBytecodeCache
            A fresh instance backed by the test's temporary directory.
        """
        return OrionisBytecodeCache(self._cache_dir)

    @staticmethod
    def _stem(key: str) -> str:
        """
        Drop the disambiguating digest appended to a cache key.

        Parameters
        ----------
        key : str
            Key returned by ``get_cache_key``.

        Returns
        -------
        str
            The readable portion of the key, without the trailing digest.
        """
        return key.rsplit(".", 1)[0]

    def testGetCacheKeyStripsHtmlExtension(self) -> None:
        """
        Strip the .html extension from the cache key.

        Validates that a template name ending in .html produces a key
        whose readable stem carries no extension.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("users/index.html")
        self.assertEqual(self._stem(key), "users.index")

    def testGetCacheKeyStripsHtmExtension(self) -> None:
        """
        Strip the .htm extension from the cache key.

        Validates that a template name ending in .htm produces a key
        without the extension.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("pages/about.htm")
        self.assertEqual(self._stem(key), "pages.about")

    def testGetCacheKeyStripsJinjaExtension(self) -> None:
        """
        Strip the .jinja extension from the cache key.

        Validates that a template name ending in .jinja produces a key
        without the extension.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("layout/base.jinja")
        self.assertEqual(self._stem(key), "layout.base")

    def testGetCacheKeyStripsJinja2Extension(self) -> None:
        """
        Strip the .jinja2 extension from the cache key.

        Validates that a template name ending in .jinja2 produces a key
        without the extension.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("emails/welcome.jinja2")
        self.assertEqual(self._stem(key), "emails.welcome")

    def testGetCacheKeyStripsJ2Extension(self) -> None:
        """
        Strip the .j2 extension from the cache key.

        Validates that a template name ending in .j2 produces a key
        without the extension.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("admin/dashboard.j2")
        self.assertEqual(self._stem(key), "admin.dashboard")

    def testGetCacheKeyConvertsSlashesToDots(self) -> None:
        """
        Convert forward slashes to dots in the cache key.

        Validates that nested template paths are flattened using dot
        separators so the key is suitable as a filename stem.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("deep/nested/path/template.html")
        self.assertEqual(self._stem(key), "deep.nested.path.template")

    def testGetCacheKeyConvertsBackslashesToDots(self) -> None:
        """
        Convert backslashes to dots in the cache key.

        Validates that Windows-style path separators are handled the
        same way as forward slashes.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("partials\\nav.html")
        self.assertEqual(self._stem(key), "partials.nav")

    def testGetCacheKeyPreservesUnknownExtension(self) -> None:
        """
        Preserve unknown extensions in the cache key.

        Validates that extensions not in the known list are kept intact
        in the returned key without stripping.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("styles/main.css")
        self.assertEqual(self._stem(key), "styles.main.css")

    def testGetCacheKeyNoExtension(self) -> None:
        """
        Return the name unchanged when no recognised extension is present.

        Validates that a template identifier without a known extension
        passes through the sanitisation step unmodified.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key = cache.get_cache_key("no_extension")
        self.assertEqual(self._stem(key), "no_extension")

    def testGetCacheKeyIsDeterministic(self) -> None:
        """
        Return the same key for the same template name.

        Validates that the appended digest is derived from the name and
        never from per-instance or random state.

        Returns
        -------
        None
            No return value.
        """
        first = self._make().get_cache_key("users/index.html")
        second = self._make().get_cache_key("users/index.html")
        self.assertEqual(first, second)

    def testGetCacheKeyDisambiguatesDifferentExtensions(self) -> None:
        """
        Keep templates sharing a stem in separate cache entries.

        Validates that mail/welcome.html and mail/welcome.j2 no longer
        normalise to the same key and therefore never share a file.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        html = cache.get_cache_key("mail/welcome.html")
        jinja = cache.get_cache_key("mail/welcome.j2")
        self.assertEqual(self._stem(html), self._stem(jinja))
        self.assertNotEqual(html, jinja)

    def testGetCacheKeyDisambiguatesDottedNames(self) -> None:
        """
        Keep dotted names apart from their slash-delimited counterpart.

        Validates that users/index.html and users.index.html produce
        different keys even though both flatten to the same stem.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        nested = cache.get_cache_key("users/index.html")
        dotted = cache.get_cache_key("users.index.html")
        self.assertNotEqual(nested, dotted)

    def testGetCacheKeyIgnoresFilenameArgument(self) -> None:
        """
        Produce the same key regardless of the filename argument.

        Validates that the optional filename parameter does not affect the
        computed cache key because the implementation intentionally ignores it.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        key_without = cache.get_cache_key("users/index.html")
        key_with = cache.get_cache_key(
            "users/index.html",
            "/abs/path/index.html",
        )
        self.assertEqual(key_without, key_with)

    def testGetCacheFilenameReturnsExpectedPath(self) -> None:
        """
        Return the absolute path string from _get_cache_filename.

        Validates that the returned path is rooted at the configured
        cache directory and ends with the .cache suffix.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        for key in ("users.index", "admin.dashboard.j2", "emails.welcome"):
            with self.subTest(key=key):
                result = cache._get_cache_filename(_StubBucket(key))
                self.assertEqual(result, str(Path(self._cache_dir) / f"{key}.cache"))

    def testGetCacheKeyStripsOnlyTheMatchingExtension(self) -> None:
        """
        Strip a single recognised extension from the cache key.

        Validates that the sanitisation loop stops at the first match so
        chained suffixes are not removed twice.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        self.assertEqual(self._stem(cache.get_cache_key("page.html.j2")), "page.html")

    def testGetCacheKeyOnEmptyNameReturnsDigestOnly(self) -> None:
        """
        Return a digest-only key for an empty template name.

        Validates that the sanitisation step never fails on a degenerate
        template identifier.

        Returns
        -------
        None
            No return value.
        """
        cache = self._make()
        self.assertEqual(self._stem(cache.get_cache_key("")), "")
