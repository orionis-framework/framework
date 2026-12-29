"""
Expose the Starlette benchmark factory.

Keep the server target stable when loading the application package.
"""

from benchmarks.http_compare.apps.starlette.app import create_application, hello

__all__ = ["create_application", "hello"]
