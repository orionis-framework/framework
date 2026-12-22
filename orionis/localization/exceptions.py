"""Provide localization operations.

Includes ``TranslationException``, ``InvalidLocaleException``,
``TranslationFileNotFoundException``, ``TranslationSyntaxException``.
"""

from __future__ import annotations


class TranslationException(Exception):
    """Represent localization failures."""


class InvalidLocaleException(TranslationException):
    """Report an empty, malformed or unsafe locale code."""


class TranslationFileNotFoundException(TranslationException):
    """Report a missing translation file."""


class TranslationSyntaxException(TranslationException):
    """Report malformed JSON or invalid translation data."""
