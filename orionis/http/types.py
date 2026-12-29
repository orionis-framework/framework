"""Define types for http."""

from orionis.http.responses import Response

type HttpResponse = Response
"""
Annotate handlers that return a constructed ``Response``. Use the concrete
schema type for direct results, including those configured by ``response.schema``.
"""
