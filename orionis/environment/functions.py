"""Provide environment operations through ``env``."""

from __future__ import annotations
from typing import Any
from orionis.environment.facade import Env


def env(key: str, default: object | None = None) -> Any:  # noqa: ANN401
    """
    Retrieve the value of an environment variable using the Env facade.

    Parameters
    ----------
    key : str
        The name of the environment variable to retrieve.
    default : object | None, optional
        The value to return if the environment variable is not found.
        Defaults to None.

    Returns
    -------
    typing.Any
        Parsed process value, or the unchanged default for a missing key.
    """
    # Retrieve the environment variable using the Env singleton instance
    return Env.get(key, default)
