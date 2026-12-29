# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise literal string transformations and boundary inputs."""

import warnings
from datetime import timedelta
from typing import get_type_hints
from unittest.mock import patch

from orionis.support.types.stringable import Stringable
from orionis.test.cases import TestCase


class TestStringableRegressions(TestCase):
    """Verify transformations independently of regex and platform side effects."""

    def testSplitWithoutPatternPreservesNativeWhitespaceRules(self) -> None:
        """
        Support the inherited no-argument split operation and its whitespace rules.

        Returns
        -------
        None
            Match native splitting for empty text, whitespace and bounded splits.
        """
        for text in ("", "  one\t two\nthree  ", "one\u00a0two"):
            with self.subTest(text=text):
                value = Stringable(text)
                self.assertEqual(value.split(), text.split())
                self.assertEqual(value.split(None, 1), text.split(None, 1))

    def testSplitRejectsInvalidChunkSizesAndLimits(self) -> None:
        """
        Reject chunk sizes and limits that cannot describe a split operation.

        Returns
        -------
        None
            Raise explicit validation errors rather than silently returning no data.
        """
        value = Stringable("abcdef")
        for pattern, limit, error in (
            (0, -1, ValueError),
            (-2, -1, ValueError),
            (True, -1, TypeError),
            (2, 0.5, TypeError),
        ):
            with self.subTest(pattern=pattern, limit=limit), self.assertRaises(error):
                value.split(pattern, limit)

    def testReplaceMatchesNativeCountSemantics(self) -> None:
        """Honor positional and keyword counts for literal and empty searches.

        Returns
        -------
        None
            Keep the fluent result type for all native replacement limits.
        """
        text = "aaaa"
        value = Stringable(text)
        for search in ("aa", ""):
            for count in (-2, -1, 0, 1, 5):
                with self.subTest(search=search, count=count):
                    expected = text.replace(search, "x", count)
                    result = value.replace(search, "x", count)
                    self.assertIsInstance(result, Stringable)
                    self.assertEqual(result, expected)
                    self.assertEqual(value.replace(search, "x", count=count), expected)

    def testReplaceLimitsEachPairAndKeepsReplacementsLiteral(self) -> None:
        """Apply the limit per pair even when matching ignores case.

        Returns
        -------
        None
            Preserve literal backslashes and reject nonintegral counts.
        """
        value = Stringable("AaBb")
        for count, expected in ((0, "AaBb"), (1, r"\1a!b"), (-2, r"\1\1!!")):
            with self.subTest(count=count):
                result = value.replace(
                    ["a", "b"],
                    [r"\1", "!"],
                    count,
                    case_sensitive=False,
                )
                self.assertEqual(result, expected)
        with self.assertRaises(TypeError):
            value.replace("a", "x", 0.5, case_sensitive=False)

    def testLiteralReplacementsPreserveBackslashes(self) -> None:
        """Treat literal replacements and separators as data.

        Returns
        -------
        None
            No return value.
        """
        cases = (
            (
                lambda: Stringable("ABC").replace("abc", r"\1", case_sensitive=False),
                r"\1",
            ),
            (lambda: Stringable("a\\\\b").deduplicate("\\"), "a\\b"),
            (lambda: Stringable("oneTwo three").snake("\\"), "one\\two\\three"),
            (lambda: Stringable("one two").slug("\\"), "one\\two"),
            (lambda: Stringable("oneTwo three").snake(""), "onetwothree"),
            (lambda: Stringable("one two").slug(""), "onetwo"),
        )
        for operation, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(operation(), expected)

    def testSequentialReplacementDoesNotRescanInsertedText(self) -> None:
        """Apply replacements to successive occurrences in the original input.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            Stringable("? ?").replaceArray("?", ["?first", "second"]),
            "?first second",
        )

    def testRegexReplacementHonorsZeroAndRejectsInvalidLimit(self) -> None:
        """Treat zero as no replacements and reject limits below minus one.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        for limit in (0, -2):
            with self.subTest(limit=limit):
                if limit == 0:
                    self.assertEqual(
                        Stringable("aaa").replaceMatches("a", "x", limit),
                        "aaa",
                    )
                else:
                    with self.assertRaises(ValueError):
                        Stringable("aaa").replaceMatches("a", "x", limit)

    def testEmptySuffixPreservesExistingText(self) -> None:
        """Handle empty suffixes consistently with native string operations.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(Stringable("text").chopEnd(""), "text")
        self.assertEqual(Stringable("text").replaceEnd("", "!"), "text!")

    def testScanReturnsWholeCapturesAndEscapesFormatLiterals(self) -> None:
        """Parse only supported placeholders and retain each complete value.

        Returns
        -------
        None
            No return value.
        """
        cases = (
            ("id=123", "id=%d", ["123"]),
            ("value=(hello)", "value=(%s)", ["hello"]),
            ("valueX123", "value.%d", []),
            ("-12 -1.25", "%d %f", ["-12", "-1.25"]),
        )
        for value, pattern, expected in cases:
            with self.subTest(pattern=pattern):
                self.assertEqual(Stringable(value).scan(pattern), expected)

    def testCaseSensitivePatternsArePlatformIndependent(self) -> None:
        """Respect case sensitivity even on Windows.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(Stringable("Report.TXT").isPattern("report.*"))
        self.assertTrue(
            Stringable("Report.TXT").isPattern("report.*", ignore_case=True),
        )

    def testMatchAcceptsSinglePassIterables(self) -> None:
        """Consume iterable patterns once before matching.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(Stringable("abc").isMatch(iter(("x", "abc"))))

    def testUlidRejectsOverflowAndAcceptsMaximum(self) -> None:
        """Require the 26-character encoding to fit in 128 bits.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(Stringable("7" + "Z" * 25).isUlid())
        for value in ("8" + "0" * 25, "Z" * 26, "0" + "\u017f" * 25):
            with self.subTest(value=value):
                self.assertFalse(Stringable(value).isUlid())

    def testDateWithoutFormatParsesIsoAndPreservesOffset(self) -> None:
        """Parse ISO dates while retaining explicit timezone information.

        Returns
        -------
        None
            No return value.
        """
        result = Stringable("2025-01-02T03:04:05+02:00").toDate(None)
        self.assertEqual(result.utcoffset(), timedelta(hours=2))
        self.assertEqual((result.year, result.month, result.day), (2025, 1, 2))

    def testDateWithoutYearPreservesTheDefaultYear(self) -> None:
        """
        Parse a day without a year using the historical default of 1900.

        Returns
        -------
        None
            Check escaped directives, padding, timezone offsets and leap days.
        """
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            for value, pattern in (
                ("02-28 +0200", "%m-%d %z"),
                ("02-28 %Y +0200", "%m-%d %%Y %z"),
                ("02-28 +0200", "%m-%2d %z"),
            ):
                with self.subTest(pattern=pattern):
                    result = Stringable(value).toDate(pattern)
                    self.assertEqual(result.isoformat(), "1900-02-28T00:00:00+02:00")
            with self.assertRaises(ValueError):
                Stringable("02-29").toDate("%m-%d")

    def testDateWithExplicitYearAcceptsLeapDay(self) -> None:
        """
        Respect two-digit, four-digit and ISO week years.

        Returns
        -------
        None
            Verify that each format resolves to the same leap day.
        """
        for value, pattern in (
            ("24-02-29 +0000", "%y-%m-%d %z"),
            ("2024-02-29 +0000", "%Y-%m-%d %z"),
            ("2024-W09-4 +0000", "%G-W%V-%u %z"),
        ):
            with self.subTest(pattern=pattern):
                result = Stringable(value).toDate(pattern)
                self.assertEqual(result.isoformat(), "2024-02-29T00:00:00+00:00")

    def testDateNormalizesTheSpringGapInTheApplicationZone(self) -> None:
        """Normalize a skipped local hour like other offset-free inputs.

        Returns
        -------
        None
            No return value.
        """
        with patch(
            "orionis.support.facades.datetime.DateTime.getTimezone",
            return_value="America/New_York",
        ):
            result = Stringable("2024-03-10T02:30").toDate(None)
        self.assertEqual(result.isoformat(), "2024-03-10T01:30:00-05:00")

    def testCryptAnnotationsDescribeReturnedStrings(self) -> None:
        """Describe the existing facade return type accurately.

        Returns
        -------
        None
            No return value.
        """
        for operation in (Stringable.encrypt, Stringable.decrypt):
            with self.subTest(operation=operation.__name__):
                self.assertIs(get_type_hints(operation)["return"], str)

    def testStripTagsHonorsAllowlistAndQuotedDelimiters(self) -> None:
        """Keep only explicitly allowed markup and parse quoted attributes.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            Stringable("<b>Hello</b><i>world</i>&amp;").stripTags("<b>"),
            "<b>Hello</b>world&",
        )
        self.assertEqual(Stringable('<b title="1 > 0">Hello</b>').stripTags(), "Hello")

    def testNegativeSubstringOffsetsUseCharacterLengths(self) -> None:
        """Measure length from the normalized negative start position.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(Stringable("abcdef").substr(-2, 2), "ef")
        self.assertEqual(Stringable("aaaaaa").substrCount("a", -2, 2), 2)
