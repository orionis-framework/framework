"""Define the command naming rules for discovery and scaffolding."""

import re

COMMAND_SIGNATURE: re.Pattern[str] = re.compile(
    r"(?:[a-z][a-z0-9]*:)?[a-z][a-z0-9]*(?:[-_][a-z0-9]+)*",
)
"""Optional alphanumeric namespace followed by a lowercase command name."""
