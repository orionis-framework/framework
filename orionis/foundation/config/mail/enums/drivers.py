"""List the supported mail drivers."""

from enum import StrEnum


class MailDriver(StrEnum):
    """
    List the supported mail drivers.

    Attributes
    ----------
    SMTP : str
        Simple Mail Transfer Protocol driver.
    FILE : str
        File-based driver.
    """

    SMTP = "smtp"
    FILE = "file"
