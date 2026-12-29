"""
Expose the Orionis benchmark factory.

Keep the server target stable when loading the application package.
"""

from benchmarks.http_compare.apps.orionis.app import create_application

__all__ = ["create_application"]
