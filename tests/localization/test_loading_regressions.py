# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Protect translation loading boundaries and runtime constructor types."""

import os
import tempfile
from pathlib import Path
from typing import get_type_hints
from unittest.mock import patch

from orionis.localization.contracts.loader import ITranslationLoader
from orionis.localization.exceptions import (
    InvalidLocaleException,
    TranslationException,
    TranslationFileNotFoundException,
)
from orionis.localization.loader import TranslationLoader
from orionis.localization.repository import TranslationRepository
from orionis.test import TestCase

if os.name == "nt":
    from _winapi import CreateJunction


class TestTranslationLoadingRegressions(TestCase):
    """Keep translation reads within the configured language directory."""

    def setUp(self) -> None:
        """Create independent language and external fixture directories.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        super().setUp()
        self._directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self._root = self._directory / "lang"
        self._root.mkdir()
        self._loader = TranslationLoader(self._root)

    def testRejectsMalformedLocalesBeforeLoading(self) -> None:
        """Reject path components and trailing newlines at the loader boundary.

        Returns
        -------
        None
            Fail unless the operation raises ``InvalidLocaleException``.
        """
        outside = self._directory / "outside.json"
        outside.write_text('{"message": "outside fixture"}', encoding="utf-8")
        for locale in (
            "",
            ".",
            "..",
            "../outside",
            "..\\outside",
            str(outside.with_suffix("")),
            "en\n",
            "en/GB",
            42,
        ):
            with self.subTest(locale=locale), self.assertRaises(InvalidLocaleException):
                self._loader.load(locale)  # pyright: ignore[reportArgumentType] - Probe a non-string locale.

    def testRejectsLocaleDirectoriesLinkedOutsideTheRoot(self) -> None:
        """Reject external directory links during loading and omit discovery.

        Returns
        -------
        None
            Fail unless the operation raises ``TranslationException``.
        """
        outside = self._directory / "external"
        outside.mkdir()
        (outside / "messages.json").write_text(
            '{"message": "outside fixture"}',
            encoding="utf-8",
        )
        linked = self._root / "en"
        if os.name == "nt":
            CreateJunction(str(outside), str(linked))
        else:
            linked.symlink_to(outside, target_is_directory=True)
        with self.subTest(operation="load"), self.assertRaises(TranslationException):
            self._loader.load("en")
        with self.subTest(operation="discovery"):
            self.assertEqual(self._loader.availableLocales(), ())

    def testResolvesConcreteConstructorAnnotations(self) -> None:
        """Resolve concrete dependency annotations used during injection.

        Returns
        -------
        None
            No return value.
        """
        for constructor, parameter, expected in (
            (TranslationLoader.__init__, "path", Path),
            (TranslationRepository.__init__, "loader", ITranslationLoader),
        ):
            with self.subTest(constructor=constructor.__qualname__):
                self.assertEqual(get_type_hints(constructor)[parameter], expected)

    def testPublicGroupsRejectLinkedDirectories(self) -> None:
        """Keep internal language aliases out of the public group index.

        Returns
        -------
        None
            Reject even an alias whose target stays under the language root.
        """
        source = self._root / ".private"
        source.mkdir()
        (source / "ui.json").write_text('{"message":"private"}', encoding="utf8")
        linked = self._root / "es"
        if os.name == "nt":
            CreateJunction(str(source), str(linked))
        else:
            linked.symlink_to(source, target_is_directory=True)
        self.assertEqual(self._loader.groupSources(("ui",)), {})
        with self.assertRaises(TranslationException):
            self._loader.loadGroups("es", ("ui",))

    def testPublicGroupsRejectHardLinks(self) -> None:
        """Prevent a public filename from linking directly to a private file.

        Returns
        -------
        None
            Skip filesystems without hard links and check both access paths.
        """
        directory = self._root / "es"
        directory.mkdir()
        source = directory / "private.json"
        source.write_text('{"title":"private"}', encoding="utf8")
        try:
            (directory / "ui.json").hardlink_to(source)
        except NotImplementedError, OSError:
            self.skipTest("This filesystem does not support hard links.")
        self.assertEqual(self._loader.groupSources(("ui",)), {})
        with self.assertRaises(TranslationException):
            self._loader.loadGroups("es", ("ui",))

    def testPreservesMissingFileErrorsDuringRead(self) -> None:
        """Translate a source disappearing after discovery to the public error.

        Returns
        -------
        None
            Fail unless the operation raises ``TranslationFileNotFoundException``.
        """
        (self._root / "en.json").write_text("{}", encoding="utf-8")
        with (
            patch.object(Path, "read_bytes", side_effect=FileNotFoundError),
            self.assertRaises(TranslationFileNotFoundException),
        ):
            self._loader.load("en")
