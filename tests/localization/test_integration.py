# ruff: noqa: PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Verify the booted translator through the language facade and view helpers."""

from orionis.foundation.application import Application
from orionis.support.facades.lang import Lang
from orionis.test import TestCase
from orionis.view.contracts.environment import IViewEnvironment


class TestLangFacadeIntegration(TestCase):
    """Validate the Lang facade against the booted application."""

    def testResolvesEachLanguageFromItsCatalog(self) -> None:
        """Resolve the same fixture key from the English and Spanish catalogs.

        Validates the wiring between the provider, the manager, and the
        translation sources of the application.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(Lang.get("Greeting", locale="es"), "Bienvenido")
        self.assertEqual(Lang.get("Greeting", locale="en"), "Welcome")

    def testSubstitutesParametersOnResolvedLines(self) -> None:
        """Substitute placeholders on the resolved line.

        Resolve the requested locale before replacing the placeholder.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            Lang.get(
                "Ready in :minutes minutes.",
                locale="es",
                minutes=7,
            ),
            "Listo en 7 minutos.",
        )

    def testEchoesKeysWithoutTranslation(self) -> None:
        """Return the key itself for unknown translations.

        Validates that the facade never raises on a missing line.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(Lang.get("Unknown Key"), "Unknown Key")

    def testPluralizesThroughTheChoiceMethod(self) -> None:
        """Select singular and plural segments through the facade.

        Validates that pluralization is reachable from application
        code without resolving the contract manually.

        Returns
        -------
        None
            No return value.
        """
        line = "There is one apple|There are :count apples"
        self.assertEqual(Lang.choice(line, 1), "There is one apple")
        self.assertEqual(Lang.choice(line, 5), "There are 5 apples")

    def testSwitchesTheActiveLocaleAtRuntime(self) -> None:
        """Switch the active locale and restore it afterwards.

        Validates that the facade exposes a single shared translator
        whose locale can be changed at runtime.

        Returns
        -------
        None
            No return value.
        """
        original = Lang.getLocale()
        try:
            Lang.setLocale("es")
            self.assertEqual(Lang.getLocale(), "es")
            self.assertEqual(Lang.get("Greeting"), "Bienvenido")
        finally:
            Lang.setLocale(original)
        self.assertEqual(Lang.getLocale(), original)

    def testDiscoversTheConfiguredLocales(self) -> None:
        """List both locales available in the test application.

        Discover locales through the same loader that resolves the messages.

        Returns
        -------
        None
            No return value.
        """
        locales = Lang.availableLocales()
        self.assertIn("en", locales)
        self.assertIn("es", locales)


class TestTranslationTemplateIntegration(TestCase):
    """Validate the translation globals inside real Jinja2 templates."""

    async def _render(self, source: str) -> str:
        """
        Render a template string through the application view engine.

        Parameters
        ----------
        source : str
            Jinja2 template source to compile and render.

        Returns
        -------
        str
            Rendered template output.
        """
        app = Application()
        environment: IViewEnvironment = await app.make(IViewEnvironment)
        template = environment.getJinjaEnvironment().from_string(source)
        return await template.render_async()

    async def testDunderGlobalTranslatesInsideTemplates(self) -> None:
        """Resolve translations through the __ template global.

        Validates the shortest alias published for view templates.

        Returns
        -------
        None
            No return value.
        """
        rendered = await self._render('{{ __("Greeting", locale="es") }}')
        self.assertEqual(rendered, "Bienvenido")

    async def testTransGlobalSubstitutesParameters(self) -> None:
        """Substitute placeholders through the trans template global.

        Validates that view parameters reach the translator untouched.

        Returns
        -------
        None
            No return value.
        """
        rendered = await self._render(
            '{{ trans("Ready in :minutes minutes.", '
            'locale="es", minutes=15) }}',
        )
        self.assertEqual(rendered, "Listo en 15 minutos.")

    async def testChoiceGlobalPluralizesInsideTemplates(self) -> None:
        """Pluralize a line through the choice template global.

        Validates that quantity-aware lines can be rendered without
        controller support.

        Returns
        -------
        None
            No return value.
        """
        rendered = await self._render(
            '{{ choice("There is one apple|There are :count apples", 3) }}',
        )
        self.assertEqual(rendered, "There are 3 apples")

    async def testLocaleGlobalExposesTheActiveLocale(self) -> None:
        """Expose the active locale through the locale global.

        Validates the value used to render the language attribute of
        the document.

        Returns
        -------
        None
            No return value.
        """
        rendered = await self._render('<html lang="{{ locale() }}">')
        self.assertEqual(rendered, f'<html lang="{Lang.getLocale()}">')

    async def testLocalesGlobalListsEveryAvailableLocale(self) -> None:
        """List every available locale through the locales global.

        Validates the data backing language switchers rendered in
        templates.

        Returns
        -------
        None
            No return value.
        """
        rendered = await self._render('{{ locales()|join(",") }}')
        for locale in ("en", "es"):
            self.assertIn(locale, rendered)

    async def testRuntimeLocaleSwitchIsVisibleInTemplates(self) -> None:
        """Reflect a runtime locale switch on the next render.

        Validates that templates always read the current state of the
        shared translator.

        Returns
        -------
        None
            No return value.
        """
        original = Lang.getLocale()
        try:
            Lang.setLocale("es")
            rendered = await self._render('{{ __("Greeting") }}|{{ locale() }}')
            self.assertEqual(rendered, "Bienvenido|es")
        finally:
            Lang.setLocale(original)
