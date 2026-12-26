# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the translator."""

from orionis.container.facades.facade import Facade
from orionis.localization.contracts.translator import ITranslator
from orionis.localization.types import MissingKeyHandler, TranslationCatalog

class Lang(Facade):
    """Translate messages and manage locale-specific dictionaries."""

    @classmethod
    def getFacadeAccessor(cls) -> type[ITranslator]:
        """Return the container key for the translator.

        Returns
        -------
        type[ITranslator]
            The ``ITranslator`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> ITranslator:
        """Resolve the translator from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        ITranslator
            The translator bound to the active application.
        """

    @classmethod
    def catalog(
        cls,
        groups: tuple[str, ...],
        locale: str | None = None,
        *,
        refresh: bool = False,
        max_bytes: int | None = None,
    ) -> TranslationCatalog:
        """Project explicitly selected groups for public clients.

        Parameters
        ----------
        groups : tuple[str, ...]
            Public group names without file extensions.
        locale : str or None, optional
            Preferred language, defaulting to the active locale.
        refresh : bool, optional
            Check source versions for local development.
        max_bytes : int or None, optional
            Bound the total bytes of public keys and lines per language.

        Returns
        -------
        TranslationCatalog
            Locale, available public languages and flat message lines.
        """

    @classmethod
    def get(cls, key: str, locale: str | None = None, **replace: object) -> str:
        """Retrieve the translation line registered under *key*.

        Parameters
        ----------
        key : str
            Translation key, either a literal source text or a dot-notated grouped
            key such as ``validation.required``.
        locale : str | None, optional
            Locale to translate into, or ``None`` for the active locale.
        **replace : object
            Placeholder values substituted into the resolved line.

        Returns
        -------
        str
            Translated line, or the key itself when missing.
        """

    @classmethod
    def has(
        cls,
        key: str,
        locale: str | None = None,
        *,
        fallback: bool = True,
    ) -> bool:
        """Determine whether a translation exists for *key*.

        Parameters
        ----------
        key : str
            Translation key to check.
        locale : str | None, optional
            Locale to inspect, or ``None`` for the active locale.
        fallback : bool, optional
            Whether the fallback locale is also inspected.

        Returns
        -------
        bool
            True when a translation line is registered for the key.
        """

    @classmethod
    def choice(
        cls,
        key: str,
        count: int,
        locale: str | None = None,
        **replace: object,
    ) -> str:
        """Retrieve a pluralized translation line based on *count*.

        Parameters
        ----------
        key : str
            Translation key containing the pluralized segments.
        count : int
            Quantity used to select the appropriate plural form.
        locale : str | None, optional
            Locale to translate into, or ``None`` for the active locale.
        **replace : object
            Placeholder values substituted into the selected segment.

        Returns
        -------
        str
            Pluralized and interpolated translation line.
        """

    @classmethod
    def setLocale(cls, locale: str) -> None:
        """Change the active locale at runtime.

        Parameters
        ----------
        locale : str
            Locale code to activate.

        Returns
        -------
        None
            The selected locale applies to subsequent translation lookups.
        """

    @classmethod
    def getLocale(cls) -> str:
        """Return the active locale.

        Returns
        -------
        str
            Locale code currently in use.
        """

    @classmethod
    def availableLocales(cls) -> tuple[str, ...]:
        """Return every locale with at least one translation source.

        Returns
        -------
        tuple[str, ...]
            Sorted locale codes discovered in the language path.
        """

    @classmethod
    def reload(cls, locale: str | None = None) -> None:
        """Discard cached translations so they are re-read from disk.

        Parameters
        ----------
        locale : str | None, optional
            Locale to reload, or ``None`` to reload every locale.

        Returns
        -------
        None
            The translator refreshes the selected locale data.
        """

    @classmethod
    def forget(cls, locale: str) -> bool:
        """Discard the cached translations for a single locale.

        Parameters
        ----------
        locale : str
            Locale code whose cache entry must be removed.

        Returns
        -------
        bool
            True when an entry was removed, False otherwise.
        """

    @classmethod
    def flush(cls) -> None:
        """Discard every cached translation map.

        Returns
        -------
        None
            The next lookup reloads any required dictionaries.
        """

    @classmethod
    def missing(cls, handler: MissingKeyHandler | None) -> None:
        """Register a handler invoked when a translation key is missing.

        Parameters
        ----------
        handler : MissingKeyHandler | None
            Callable invoked on missing keys, or ``None`` to remove the current
            handler.

        Returns
        -------
        None
            The translator uses the callback for unresolved keys.
        """
