"""
Measure route compilation, cached lookups and OpenAPI generation.

Run ``python -m benchmarks.openapi.run`` to print one JSON record per route count.
"""

import json
import tracemalloc
from statistics import median
from timeit import repeat
from orionis.http.openapi.builder import build_document
from orionis.http.routes.fluent import FluentRoute
from orionis.http.routes.route_cache import RouteCache
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.http.routes.route_resolver import RouteResolver


def product(item: int) -> dict[str, int]:
    """
    Provide a typed route signature for OpenAPI inspection.

    Parameters
    ----------
    item : int
        Path parameter identifying the requested item.

    Returns
    -------
    dict[str, int]
        Declared response schema for the benchmark. The handler never returns.

    Raises
    ------
    AssertionError
        If the benchmark dispatches the handler during schema generation.
    """
    message = f"Unexpected action invocation for item {item}"
    raise AssertionError(message)


def measure(size: int) -> dict:
    """
    Measure one route table and compare its fresh and cached OpenAPI documents.

    Parameters
    ----------
    size : int
        Number of distinct dynamic routes sharing one typed handler.

    Returns
    -------
    dict
        Route count, median compile and generation times in milliseconds,
        median lookup time in microseconds and peak traced memory in KiB.

    Raises
    ------
    ValueError
        If generation reports errors, the path count differs from ``size``
        or the cached table produces a different document.
    """
    routes = [
        {
            **FluentRoute("GET", f"/items/{i}/{{item:int}}", product).export(),
            "kind": "api",
        }
        for i in range(size)
    ]

    def compile_table() -> dict:
        """
        Compile a fresh routing table for one startup measurement.

        Returns
        -------
        dict
            Compiled routes for the requested inventory size.
        """
        return RouteCompiler().compile(routes, None)[0]

    table = compile_table()
    cache = RouteCache()
    restored, _ = cache.fromCache(json.loads(json.dumps(cache.toCache(table, None))))
    resolver = RouteResolver(restored)
    resolver.resolve("GET", "/items/0/1")
    lookups = 20_000
    timings = {
        "routes": size,
        "compile_ms": round(1_000 * median(repeat(compile_table, number=1)), 3),
        "cached_lookup_us": round(
            1_000_000
            * median(
                repeat(
                    lambda: resolver.resolve("GET", "/items/0/1"),
                    number=lookups,
                ),
            )
            / lookups,
            3,
        ),
    }

    def generate() -> dict:
        """
        Build the OpenAPI document directly from the compiled routes.

        Returns
        -------
        dict
            Document containing one path per benchmark route.

        Raises
        ------
        ValueError
            If the builder reports errors or the path count is incorrect.
        """
        result = build_document(table, app=None)
        if result.has_errors or len(result.document["paths"]) != size:
            message = "Inventory failed"
            raise ValueError(message)
        return result.document

    if generate() != build_document(restored, app=None).document:
        message = "Restored and fresh inventories differ"
        raise ValueError(message)
    timings["generate_ms"] = round(1_000 * median(repeat(generate, number=1)), 3)
    tracemalloc.start()
    try:
        generate()
        timings["peak_kib"] = tracemalloc.get_traced_memory()[1] // 1024
    finally:
        tracemalloc.stop()
    return timings


if __name__ == "__main__":
    for count in (10, 100, 1_000):
        print(json.dumps(measure(count)), flush=True)  # noqa: T201 - benchmark report
