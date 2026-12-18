"""Measure compiled route inventory cost with python -m tools.openapi.benchmark."""

import json
import tracemalloc
from statistics import median
from timeit import repeat
from orionis.http.routes.fluent import FluentRoute
from orionis.http.routes.route_cache import RouteCache
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.http.routes.route_resolver import RouteResolver


def product(item: int) -> dict[str, int]:
    """Declare a signature without allowing the exporter to run the handler."""
    message = f"Unexpected action invocation for item {item}"
    raise AssertionError(message)


def measure(size: int) -> dict:
    """Time an independent table, then inspect its hot path and export.

    Parameters
    ----------
    size : int
        Number of distinct dynamic routes sharing one typed handler.

    Returns
    -------
    dict
        Median elapsed times and peak additional allocations during one build.
    """
    routes = [
        {
            **FluentRoute("GET", "/items/" + str(i) + "/{item:int}", product).export(),
            "kind": "api",
        }
        for i in range(size)
    ]

    def compile_table() -> dict:
        """Compile every method and path for one startup."""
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
            1_000_000 * median(repeat(
                lambda: resolver.resolve("GET", "/items/0/1"), number=lookups,
            )) / lookups, 3,
        ),
    }
    if RouteCache.VERSION < 5:  # noqa: PLR2004 - pre-documentation baseline
        return timings

    # The baseline checkout does not provide an exporter.
    from orionis.http.openapi.builder import build_document  # noqa: PLC0415

    def export() -> dict:
        """Generate a private inventory without a server or network traffic."""
        result = build_document(table, app=None)
        if result.has_errors or result.report["selected"] != size:
            message = "Inventory failed"
            raise ValueError(message)
        return result.document

    if export() != build_document(restored, app=None).document:
        message = "Restored and fresh inventories differ"
        raise ValueError(message)
    timings["export_ms"] = round(1_000 * median(repeat(export, number=1)), 3)
    tracemalloc.start()
    try:
        export()
        timings["peak_kib"] = tracemalloc.get_traced_memory()[1] // 1024
    finally:
        tracemalloc.stop()
    return timings


if __name__ == "__main__":
    for count in (10, 100, 1_000):
        print(json.dumps(measure(count)), flush=True)  # noqa: T201 - benchmark report
