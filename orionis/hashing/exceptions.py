"""Provide hashing operations.

Includes ``HashException``, ``HashConfigurationException``,
``HashDriverNotSupportedException``, ``MissingHashDependencyException``.
"""


class HashException(Exception):
    """Represent hashing failures."""


class HashConfigurationException(HashException):
    """Report invalid cost parameters for the hashing driver."""


class HashDriverNotSupportedException(HashException):
    """Report an unsupported hashing driver."""


class MissingHashDependencyException(HashException):
    """Report a missing dependency for the hashing driver."""
