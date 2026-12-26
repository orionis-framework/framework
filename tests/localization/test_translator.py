# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.localization.translator``."""

import tempfile
from pathlib import Path
from unittest.mock import patch
from orionis.localization.contracts.translator import ITranslator
from orionis.localization.exceptions import (
    InvalidLocaleException,
    TranslationSyntaxException,
)
from orionis.localization.loader import TranslationLoader
from orionis.localization.repository import TranslationRepository
from orionis.localization.translator import Translator
from orionis.test import TestCase

# Spanish fixture acting as the active locale.
_SPANISH_SOURCE = (
    '{"Welcome": "Bienvenido", "Hello :name": "Hola :name", "Shared": "Compartido"}'
)

# English fixture acting as the fallback locale.
_ENGLISH_SOURCE = (
    '{"Welcome": "Welcome", "Only English": "English fallback", "Shared": "Shared"}'
)


class _MissingRecorder:
    """Provide a Missing-key handler double recording every invocation."""

    __slots__ = ("calls", "line")

    def __init__(self, line: str | None) -> None:
        """Initialize ``line`` and ``calls``.

        Parameters
        ----------
        line : str | None
            Translation text to return, or None for a missing line.

        Returns
        -------
        None
            No return value.
        """
        self.line = line
        self.calls: list[tuple[str, str]] = []

    def __call__(self, key: str, locale: str) -> str | None:
        """
        Record the missing key and return the configured line.

        Parameters
        ----------
        key : str
            Translation key that produced no match.
        locale : str
            Locale in which the key was requested.

        Returns
        -------
        str | None
            Configured replacement line, or None to echo the key.
        """
        self.calls.append((key, locale))
        return self.line


class _TranslatorFixture(TestCase):
    """Provide a translator wired to isolated translation sources."""

    def setUp(self) -> None:
        """
        Build a translator over a temporary language directory.

        Guarantees that every test observes its own translation sources
        and its own cache.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        super().setUp()
        self._root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self._writeSource("es.json", _SPANISH_SOURCE)
        self._writeSource("en.json", _ENGLISH_SOURCE)
        self._loader = TranslationLoader(self._root)
        self._repository = TranslationRepository(self._loader)
        self._translator = self._makeTranslator()

    def _writeSource(self, name: str, payload: str) -> None:
        """
        Write or overwrite one of the fixture translation files.

        Parameters
        ----------
        name : str
            File name relative to the language directory.
        payload : str
            Raw JSON text stored with UTF-8 encoding.

        Returns
        -------
        None
            No return value.
        """
        (self._root / name).write_text(payload, encoding="utf-8")

    def _makeTranslator(self, locale: str = "es", fallback: str = "en") -> Translator:
        """
        Build a translator bound to the fixture collaborators.

        Parameters
        ----------
        locale : str
            Active locale of the translator.
        fallback : str
            Locale used when a translation is missing.

        Returns
        -------
        Translator
            Translator sharing the fixture loader and repository.
        """
        return Translator(
            locale=locale,
            fallback=fallback,
            loader=self._loader,
            repository=self._repository,
        )


class TestPublicCatalog(_TranslatorFixture):
    """Isolate grouped translations from private messages and locale overrides."""

    def setUp(self) -> None:
        """Prepare separate public and private sources.

        Returns
        -------
        None
            Create grouped files and a colliding root entry.
        """
        super().setUp()
        (self._root / "es").mkdir()
        (self._root / "en").mkdir()
        self._writeSource("en/ui.json", '{"title":"Hello", "save":"Save"}')
        self._writeSource("es/ui.json", '{"title":"Hola"}')
        self._writeSource("es.json", '{"ui.title":"private root"}')
        self._writeSource("es/ui.extra.json", '{"title":"private sibling"}')
        self._writeSource("es/admin.json", '{"title":"private admin"}')

    def testSelectsOnlyPublicGroups(self) -> None:
        """Preserve literal punctuation and restrict fallback to selected files.

        Returns
        -------
        None
            Compare ordinary and projected lookups with overlapping keys.
        """
        self._writeSource(
            "es/labels.json",
            '{"validation":{"Email must be a string.":"Correo no válido.",'
            '"Cargando...":"Espere..."}}',
        )
        self.assertEqual(self._translator.get("ui.title"), "private root")
        groups = ("ui", "labels")
        result = self._translator.catalog(groups)
        self.assertEqual(result["locales"], ["en", "es"])
        self.assertEqual(result["locale"], "es")
        self.assertEqual(
            result["messages"],
            {
                "ui.title": "Hola",
                "ui.save": "Save",
                "labels.validation.Email must be a string.": "Correo no válido.",
                "labels.validation.Cargando...": "Espere...",
            },
        )
        result["messages"]["ui.title"] = "mutated"
        result["locales"].clear()
        missing = self._translator.catalog(groups, locale="es-MX")
        self.assertEqual(missing["messages"], {"ui.title": "Hello", "ui.save": "Save"})
        self.assertEqual(missing["locales"], ["en", "es"])
        self.assertEqual(missing["locale"], "es-MX")
        self.assertEqual(self._translator.getLocale(), "es")
        self.assertEqual(
            self._translator.catalog(groups)["messages"]["ui.title"],
            "Hola",
        )
        self.assertEqual(self._translator.catalog(())["messages"], {})

    def testInvalidation(self) -> None:
        """Refresh cached public lines through normal translator invalidation.

        Returns
        -------
        None
            Verify explicit, global and development refresh semantics.
        """
        translator = self._translator
        groups = ("ui",)
        self._writeSource("es/admin.json", "{broken")
        with patch.object(
            Path,
            "read_bytes",
            autospec=True,
            side_effect=Path.read_bytes,
        ) as read:
            translator.catalog(groups)
            translator.catalog(groups, refresh=True)
            self.assertEqual(read.call_count, 2)
        self._writeSource("es/ui.json", '{"title":"Saludos"}')
        self.assertEqual(translator.catalog(groups)["messages"]["ui.title"], "Hola")
        translator.reload("es")
        self.assertEqual(translator.catalog(groups)["messages"]["ui.title"], "Saludos")
        self._writeSource("en/ui.json", '{"save":"Save now"}')
        self.assertTrue(translator.forget("en"))
        self.assertEqual(translator.catalog(groups)["messages"]["ui.save"], "Save now")
        (self._root / "es/ui.json").unlink()
        result = translator.catalog(groups, refresh=True)
        self.assertEqual(result["locales"], ["en"])
        self.assertEqual(result["messages"], {"ui.save": "Save now"})
        self._writeSource("es/ui.json", '{"title":"Nueva"}')
        translator.flush()
        self.assertEqual(translator.catalog(groups)["messages"]["ui.title"], "Nueva")

    def testRefreshInvalidatesOnlyChangedServerLanguages(self) -> None:
        """Refresh merged server maps when selected groups change on disk.

        Returns
        -------
        None
            Preserve unrelated cached languages and private root overrides.
        """
        groups = ("ui",)
        translator = self._translator
        translator.catalog(groups, refresh=True)
        self.assertEqual(translator.get("ui.save"), "Save")
        fallback = self._repository.get("en")
        self._writeSource("es/ui.json", '{"save":"Guardar"}')
        self.assertEqual(translator.catalog(groups)["messages"]["ui.save"], "Save")
        refreshed = translator.catalog(groups, refresh=True)
        self.assertEqual(refreshed["messages"]["ui.save"], "Guardar")
        self.assertEqual(translator.get("ui.save"), "Guardar")
        self.assertEqual(translator.get("ui.title"), "private root")
        self.assertIs(self._repository.get("en"), fallback)
        (self._root / "es/ui.json").unlink()
        translator.catalog(groups, refresh=True)
        self.assertEqual(translator.get("ui.save"), "Save")

    def testMissingLanguagesPreserveFallbackAtCapacity(self) -> None:
        """Avoid evicting a real catalog to cache languages without public groups.

        Returns
        -------
        None
            Read the fallback once for multiple distinct missing languages.
        """
        repository = TranslationRepository(self._loader, max_locales=1)
        with patch.object(
            Path,
            "read_bytes",
            autospec=True,
            side_effect=Path.read_bytes,
        ) as read:
            for locale in ("es-MX", "es-CO", "fr"):
                result = repository.catalog(("ui",), locale, "en")
                self.assertEqual(result["messages"]["ui.save"], "Save")
            self.assertEqual(read.call_count, 1)

    def testPublicFilenamesMatchExactly(self) -> None:
        """Apply the same public filename rules on case-insensitive filesystems.

        Returns
        -------
        None
            Omit nonmatching group names and extensions from the public index.
        """
        self._writeSource("es/staff.JSON", '{"title":"private"}')
        self._writeSource("en/Staff.json", '{"title":"private"}')
        groups = ("staff",)
        self.assertEqual(self._translator.catalog(groups)["locales"], [])
        self.assertEqual(self._translator.catalog(groups)["messages"], {})

    def testRejectsUnsafePublicSources(self) -> None:
        """Reject invalid locales, aliases and ambiguous public entries.

        Returns
        -------
        None
            Check that no malformed source becomes a client message.
        """
        with self.assertRaises(InvalidLocaleException):
            self._translator.catalog(("ui",), locale="../en")
        with self.assertRaises(ValueError):
            self._translator.catalog(("../admin",))
        for payload in (
            '{"login":{"title":"a"},"login.title":"b"}',
            '{"title":"a","title":"b"}',
            r'{"login":{"title":"a","ti\u0074le":"b"}}',
            r'{"title":"\ud800"}',
            '{"unsafe.__proto__.key":"x"}',
            '{"constructor":"x"}',
            '{"messages":["x"]}',
            '{"count":2}',
            "[]",
            "{invalid",
        ):
            self._writeSource("es/ui.json", payload)
            self._translator.reload("es")
            with (
                self.subTest(payload=payload),
                self.assertRaises(TranslationSyntaxException),
            ):
                self._translator.catalog(("ui",))

    def testBoundsFlattenedLines(self) -> None:
        """Count repeated prefixes and UTF-8 bytes before caching public lines.

        Returns
        -------
        None
            Enforce a tighter budget after a cache hit without changing server lookups.
        """
        self._writeSource("es/labels.json", '{"items":{"one":"á", "two":"á"}}')
        groups = ("ui", "labels")
        budget = len(b"ui.titleHola") + 2 * len("labels.items.oneá".encode())
        self.assertEqual(
            self._translator.catalog(groups, max_bytes=budget)["messages"][
                "labels.items.two"
            ],
            "á",
        )
        with self.assertRaises(TranslationSyntaxException):
            self._translator.catalog(groups, max_bytes=budget - 1)
        self.assertEqual(self._translator.get("labels.items.two"), "á")


class TestTranslatorDefinition(_TranslatorFixture):
    """Validate the structural contract of the translator."""

    def testImplementsTheTranslatorContract(self) -> None:
        """Implement the declared translator contract.

        Validates that the translator can be injected wherever the
        contract is required.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(self._translator, ITranslator)

    def testInstancesDoNotCarryAnInstanceDictionary(self) -> None:
        """Keep translator instances free of an instance dictionary.

        Validates that the declared slots are effective, which requires
        the contract to declare empty slots as well.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(hasattr(self._translator, "__dict__"))

    def testConstructorRejectsAMalformedActiveLocale(self) -> None:
        """Reject a malformed active locale at construction time.

        Validates that the translator is the single boundary enforcing
        safe locale codes.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(InvalidLocaleException):
            self._makeTranslator(locale="../etc")

    def testConstructorRejectsAMalformedFallbackLocale(self) -> None:
        """Reject a malformed fallback locale at construction time.

        Validates that the fallback code is validated with the same
        rules as the active locale.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(InvalidLocaleException):
            self._makeTranslator(fallback="en/../es")


class TestTranslatorLookup(_TranslatorFixture):
    """Validate translation resolution and fallback chaining."""

    def testResolvesLinesFromTheActiveLocale(self) -> None:
        """Resolve a line from the active locale.

        Validates the primary lookup performed before any fallback.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.get("Welcome"), "Bienvenido")

    def testExplicitLocaleOverridesTheActiveOne(self) -> None:
        """Resolve a line from an explicitly requested locale.

        Validates per-call locale selection without mutating the
        translator state.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.get("Welcome", locale="en"), "Welcome")
        self.assertEqual(self._translator.getLocale(), "es")

    def testFallsBackToTheFallbackLocale(self) -> None:
        """Resolve a missing line from the fallback locale.

        Validates the second stage of the documented lookup order.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.get("Only English"), "English fallback")

    def testEchoesTheKeyWhenNoTranslationExists(self) -> None:
        """Return the key itself when no translation exists.

        Validates the final stage of the lookup order, which keeps
        templates readable while translations are missing.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.get("Unknown Key"), "Unknown Key")

    def testSkipsTheFallbackWhenItIsTheRequestedLocale(self) -> None:
        """Avoid a second lookup when the target is the fallback locale.

        Validates that the fallback stage is skipped when it would
        repeat the primary lookup.

        Returns
        -------
        None
            No return value.
        """
        with patch.object(
            TranslationRepository,
            "get",
            wraps=self._repository.get,
        ) as get_locale:
            self.assertEqual(self._translator.get("Ghost", locale="en"), "Ghost")
        get_locale.assert_called_once_with("en")

    def testRejectsAMalformedExplicitLocale(self) -> None:
        """Reject a malformed locale requested per call.

        Validates that untrusted locale codes never reach the loader.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(InvalidLocaleException):
            self._translator.get("Welcome", locale="")


class TestTranslatorExistence(_TranslatorFixture):
    """Validate existence checks over the translation maps."""

    def testFindsKeysDeclaredInTheActiveLocale(self) -> None:
        """Report a key declared in the active locale.

        Validates the primary existence check.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(self._translator.has("Welcome"))

    def testFindsKeysDeclaredOnlyInTheFallbackLocale(self) -> None:
        """Report a key declared only in the fallback locale.

        Validates that the fallback locale participates in the check by
        default.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(self._translator.has("Only English"))

    def testIgnoresTheFallbackWhenDisabled(self) -> None:
        """Ignore the fallback locale when explicitly disabled.

        Validates the strict mode used to detect untranslated lines.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(self._translator.has("Only English", fallback=False))

    def testReturnsFalseWhenTheTargetIsTheFallbackLocale(self) -> None:
        """Avoid a redundant check when the target is the fallback.

        Validates that a missing key in the fallback locale is reported
        as absent without a second lookup.

        Returns
        -------
        None
            No return value.
        """
        with patch.object(
            TranslationRepository,
            "get",
            wraps=self._repository.get,
        ) as get_locale:
            self.assertFalse(self._translator.has("Unknown Key", locale="en"))
        get_locale.assert_called_once_with("en")

    def testReturnsFalseForUnknownKeys(self) -> None:
        """Report an unknown key as absent.

        Validates the negative case of the existence check.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(self._translator.has("Unknown Key"))

    def testRejectsAMalformedExplicitLocale(self) -> None:
        """Reject a malformed locale requested per call.

        Validates that existence checks enforce the same locale rules
        as translation lookups.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(InvalidLocaleException):
            self._translator.has("Welcome", locale="es!")


class TestTranslatorReplacements(_TranslatorFixture):
    """Validate placeholder interpolation on resolved lines."""

    def testSubstitutesLowercasePlaceholders(self) -> None:
        """Substitute the raw placeholder variant.

        Validates the base case of parameter interpolation.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            self._translator.get("Hello :name", name="Carlos"),
            "Hola Carlos",
        )

    def testSubstitutesCapitalizedAndUppercasedVariants(self) -> None:
        """Substitute the capitalized and uppercased variants.

        Validates that a single parameter feeds the three documented
        placeholder casings.

        Returns
        -------
        None
            No return value.
        """
        line = ":name | :Name | :NAME"
        self.assertEqual(
            self._translator.get(line, name="carlos"),
            "carlos | Carlos | CARLOS",
        )

    def testLongerParameterNamesAreAppliedFirst(self) -> None:
        """Apply longer parameter names before shorter ones.

        Validates that a short name never shadows a longer placeholder
        sharing its prefix.

        Returns
        -------
        None
            No return value.
        """
        line = ":name greets :name_full"
        self.assertEqual(
            self._translator.get(line, name="Ana", name_full="Ana Ruiz"),
            "Ana greets Ana Ruiz",
        )

    def testCoercesNonStringReplacementValues(self) -> None:
        """Coerce non-string replacement values into text.

        Validates that numeric parameters can be interpolated without
        an explicit conversion by the caller.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.get("Total: :total", total=7), "Total: 7")

    def testLeavesTheLineUntouchedWithoutParameters(self) -> None:
        """Skip interpolation when no parameter is provided.

        Validates the fast path that avoids scanning lines without
        placeholders.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.get("Hello :name"), "Hola :name")


class TestTranslatorMissingHandler(_TranslatorFixture):
    """Validate the hook invoked when a key cannot be resolved."""

    def testHandlerSuppliesTheResolvedLine(self) -> None:
        """Use the line returned by the missing-key handler.

        Validates that the hook can replace the default key echo.

        Returns
        -------
        None
            No return value.
        """
        self._translator.missing(_MissingRecorder("Sin traduccion"))
        self.assertEqual(self._translator.get("Ghost"), "Sin traduccion")

    def testHandlerReceivesTheKeyAndTheTargetLocale(self) -> None:
        """Pass the key and the target locale to the handler.

        Validates the payload reporting tools rely on to collect
        untranslated lines.

        Returns
        -------
        None
            No return value.
        """
        recorder = _MissingRecorder("x")
        self._translator.missing(recorder)
        self._translator.get("Ghost", locale="en")
        self.assertEqual(recorder.calls, [("Ghost", "en")])

    def testHandlerReturningNoLineFallsBackToTheKey(self) -> None:
        """Echo the key when the handler returns no line.

        Validates that a reporting-only handler does not break the
        rendered output.

        Returns
        -------
        None
            No return value.
        """
        self._translator.missing(_MissingRecorder(None))
        self.assertEqual(self._translator.get("Ghost"), "Ghost")

    def testHandlerCanBeRemoved(self) -> None:
        """Restore the default behaviour when the handler is removed.

        Validates that passing None detaches a previously registered
        hook.

        Returns
        -------
        None
            No return value.
        """
        self._translator.missing(_MissingRecorder("Sin traduccion"))
        self._translator.missing(None)
        self.assertEqual(self._translator.get("Ghost"), "Ghost")


class TestTranslatorPluralization(_TranslatorFixture):
    """Validate segment selection for pluralized lines."""

    def testSelectsTheSingularSegmentForOne(self) -> None:
        """Select the first segment for a count of one.

        Validates the positional rule applied without explicit
        conditions.

        Returns
        -------
        None
            No return value.
        """
        line = "Una manzana|:count manzanas"
        self.assertEqual(self._translator.choice(line, 1), "Una manzana")

    def testSelectsThePluralSegmentForOtherCounts(self) -> None:
        """Select the second segment for any other count.

        Validates the plural branch of the positional rule.

        Returns
        -------
        None
            No return value.
        """
        line = "Una manzana|:count manzanas"
        self.assertEqual(self._translator.choice(line, 5), "5 manzanas")

    def testReusesTheSingleSegmentForEveryCount(self) -> None:
        """Reuse the only segment when no plural form exists.

        Validates that a line without separators is always usable.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.choice("Sin plural", 9), "Sin plural")

    def testMatchesExactConditions(self) -> None:
        """Select the segment whose exact condition matches the count.

        Validates the ``{n}`` syntax, which takes precedence over the
        positional rule.

        Returns
        -------
        None
            No return value.
        """
        line = "{0} ninguna|{1} una manzana|[2,*] :count manzanas"
        self.assertEqual(self._translator.choice(line, 0), "ninguna")
        self.assertEqual(self._translator.choice(line, 1), "una manzana")
        self.assertEqual(self._translator.choice(line, 7), "7 manzanas")

    def testMatchesTheWildcardExactCondition(self) -> None:
        """Select the segment declaring a wildcard exact condition.

        Validates the catch-all ``{*}`` form.

        Returns
        -------
        None
            No return value.
        """
        line = "{*} cualquiera|otra"
        self.assertEqual(self._translator.choice(line, 42), "cualquiera")

    def testMatchesBoundedRanges(self) -> None:
        """Select the segment whose bounded range contains the count.

        Validates that both bounds of a range are evaluated.

        Returns
        -------
        None
            No return value.
        """
        line = "[0,1] pocas|[2,4] varias|[5,*] muchas"
        self.assertEqual(self._translator.choice(line, 1), "pocas")
        self.assertEqual(self._translator.choice(line, 3), "varias")
        self.assertEqual(self._translator.choice(line, 9), "muchas")

    def testIgnoresNonNumericExactConditions(self) -> None:
        """Fall back to the positional rule for invalid exact conditions.

        Validates that a malformed condition never selects a segment by
        accident.

        Returns
        -------
        None
            No return value.
        """
        line = "{x} primera|segunda"
        self.assertEqual(self._translator.choice(line, 1), "primera")
        self.assertEqual(self._translator.choice(line, 2), "segunda")

    def testIgnoresNonNumericRangeBounds(self) -> None:
        """Fall back to the positional rule for invalid range bounds.

        Validates that a malformed bound is treated as a failed match
        instead of an error.

        Returns
        -------
        None
            No return value.
        """
        line = "[a,*] primera|segunda"
        self.assertEqual(self._translator.choice(line, 5), "segunda")

    def testInjectsTheCountPlaceholderAutomatically(self) -> None:
        """Expose the count under the ``:count`` placeholder.

        Validates that pluralized lines can render the quantity without
        an explicit parameter.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            self._translator.choice("Hay :count manzanas", 3),
            "Hay 3 manzanas",
        )

    def testSubstitutesAdditionalParameters(self) -> None:
        """Interpolate extra parameters into the selected segment.

        Validates that pluralization and interpolation compose.

        Returns
        -------
        None
            No return value.
        """
        line = "Una manzana de :owner|:count manzanas de :owner"
        self.assertEqual(
            self._translator.choice(line, 2, owner="Ana"),
            "2 manzanas de Ana",
        )

    def testResolvesTheLineFromTheRequestedLocale(self) -> None:
        """Resolve the pluralized line from an explicit locale.

        Validates that pluralization honours per-call locale selection.

        Returns
        -------
        None
            No return value.
        """
        self._writeSource("en.json", '{"apples": "one apple|:count apples"}')
        self._repository.flush()
        self.assertEqual(
            self._translator.choice("apples", 4, locale="en"),
            "4 apples",
        )


class TestTranslatorLocaleManagement(_TranslatorFixture):
    """Validate runtime locale switching and discovery."""

    def testReportsTheActiveLocale(self) -> None:
        """Report the locale currently in use.

        Validates the accessor consumed by the template globals.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.getLocale(), "es")

    def testSwitchesTheActiveLocaleAtRuntime(self) -> None:
        """Apply a new active locale immediately.

        Validates that subsequent lookups use the newly selected
        locale.

        Returns
        -------
        None
            No return value.
        """
        self._translator.setLocale("en")
        self.assertEqual(self._translator.getLocale(), "en")
        self.assertEqual(self._translator.get("Welcome"), "Welcome")

    def testRejectsMalformedLocaleCodes(self) -> None:
        """Reject locale codes that are unsafe for path resolution.

        Validates the anti-traversal guard enforced at this boundary.

        Returns
        -------
        None
            No return value.
        """
        for candidate in ("", "../etc", "es/es", "es.json", "es ", "_es", "en\n"):
            with (
                self.subTest(locale=candidate),
                self.assertRaises(InvalidLocaleException),
            ):
                self._translator.setLocale(candidate)

    def testRejectsLocaleCodesThatAreNotStrings(self) -> None:
        """Reject a locale code that is not a string.

        Validates that the guard runs before any regular expression
        matching.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(InvalidLocaleException):
            self._translator.setLocale(42)  # type: ignore[arg-type]

    def testAcceptsRegionAndScriptSubtags(self) -> None:
        """Accept locale codes carrying region or script subtags.

        Validates that the guard does not reject legitimate BCP 47
        style codes.

        Returns
        -------
        None
            No return value.
        """
        for candidate in ("en", "en_US", "en-US", "zh-Hant-TW"):
            with self.subTest(locale=candidate):
                self._translator.setLocale(candidate)
                self.assertEqual(self._translator.getLocale(), candidate)

    def testDiscoversTheAvailableLocales(self) -> None:
        """Expose the locales discovered by the loader.

        Validates the delegation used by the template globals to render
        language switchers.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.availableLocales(), ("en", "es"))


class TestTranslatorCacheManagement(_TranslatorFixture):
    """Validate cache invalidation exposed by the translator."""

    def testReloadOfASingleLocalePicksUpFileChanges(self) -> None:
        """Re-read one locale after invalidating it.

        Validates the targeted invalidation used when a single language
        file changes.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._translator.get("Welcome"), "Bienvenido")
        self._writeSource("es.json", '{"Welcome": "Hola de nuevo"}')
        self._translator.reload("es")
        self.assertEqual(self._translator.get("Welcome"), "Hola de nuevo")

    def testReloadWithoutLocaleDiscardsEveryLocale(self) -> None:
        """Re-read every locale when no locale is supplied.

        Validates the bulk invalidation used after a deployment.

        Returns
        -------
        None
            No return value.
        """
        self._translator.get("Welcome")
        self._translator.get("Welcome", locale="en")
        self._writeSource("es.json", '{"Welcome": "Nuevo"}')
        self._writeSource("en.json", '{"Welcome": "New"}')
        self._translator.reload()
        self.assertEqual(self._translator.get("Welcome"), "Nuevo")
        self.assertEqual(self._translator.get("Welcome", locale="en"), "New")

    def testReloadRejectsMalformedLocales(self) -> None:
        """Reject a malformed locale on targeted invalidation.

        Validates that cache management enforces the same locale rules
        as lookups.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(InvalidLocaleException):
            self._translator.reload("../etc")

    def testForgetReportsWhetherAnEntryWasRemoved(self) -> None:
        """Report whether the invalidated locale was cached.

        Validates the boolean contract used to detect a no-op
        invalidation.

        Returns
        -------
        None
            No return value.
        """
        self._translator.get("Welcome")
        self.assertTrue(self._translator.forget("es"))
        self.assertFalse(self._translator.forget("es"))

    def testForgetRejectsMalformedLocales(self) -> None:
        """Reject a malformed locale when discarding a cache entry.

        Validates that the guard also protects the eviction path.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(InvalidLocaleException):
            self._translator.forget("es/es")

    def testFlushDiscardsEveryCachedLocale(self) -> None:
        """Discard every cached locale in a single call.

        Validates the shortcut exposed for full cache invalidation.

        Returns
        -------
        None
            No return value.
        """
        self._translator.get("Welcome")
        self._translator.flush()
        self.assertEqual(self._repository.loadedLocales(), ())
