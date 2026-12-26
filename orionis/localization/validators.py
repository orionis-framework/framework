"""Validate locale codes shared by translators and filesystem loaders."""

import re

from orionis.localization.exceptions import InvalidLocaleException

_LOCALE_PATTERN = re.compile(r"[A-Za-z0-9]+(?:[_-][A-Za-z0-9]+)*")
"""Accept alphanumeric locale segments separated by hyphens or underscores."""
_GROUP_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
"""Select one JSON filename stem without paths, extensions or wildcards."""


def validate_groups(groups: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """Normalize an explicit list of translation group names.

    Parameters
    ----------
    groups : tuple[str, ``...``] or list[str]
        Public group names without file extensions.

    Returns
    -------
    tuple[str, ``...``]
        Unique group names in declared order.

    Raises
    ------
    TypeError
        If the value is not a list or tuple.
    ValueError
        If a name is unsafe or duplicated.
    """
    if not isinstance(groups, (tuple, list)):
        message = "Translation groups must be a list or tuple."
        raise TypeError(message)
    names = set()
    for group in groups:
        if (
            not isinstance(group, str)
            or not _GROUP_PATTERN.fullmatch(group)
            or group in {"constructor", "prototype"}
            or group.casefold() in names
        ):
            message = "Use unique translation group names without paths or extensions."
            raise ValueError(message)
        names.add(group.casefold())
    return tuple(groups)


def validate_locale(locale: str) -> str:
    """Validate a locale code and return its original spelling.

    Parameters
    ----------
    locale : str
        Locale code to validate without normalizing its case or separators.

    Returns
    -------
    str
        The unchanged, validated locale code.

    Raises
    ------
    orionis.localization.InvalidLocaleException
        If the locale is empty, malformed, or unsafe for path use.
    """
    if not isinstance(locale, str) or _LOCALE_PATTERN.fullmatch(locale) is None:
        error_msg = f"Invalid locale code: {locale!r}"
        raise InvalidLocaleException(error_msg)
    return locale
