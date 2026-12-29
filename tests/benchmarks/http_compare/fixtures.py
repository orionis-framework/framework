"""
Build reusable HTTP measurements, server versions and chart data.

Return fresh samples so one test can alter a report without affecting another.
"""

import tomllib
from typing import Any

from benchmarks.http_compare import run as compare_run
from benchmarks.http_compare.client import parse_measurement
from benchmarks.http_compare.report import aggregate_samples


def measurement() -> dict[str, Any]:
    """
    Build an oha payload with HTTP errors and transport failures.

    Returns
    -------
    dict[str, Any]
        Fixture counts and timings with an intentionally inflated client rate.
    """
    # Inflate the client rate to prove throughput is recomputed from HTTP 200.
    return {
        "statusCodeDistribution": {"200": 100, "404": 7, "500": 2},
        "errorDistribution": {"connection refused": 3, "timeout": 4},
        "summary": {"total": 2.5, "average": 0.012, "requestsPerSec": 999999},
        "latencyPercentiles": {"p50": 0.008, "p95": 0.03, "p99": 0.05},
    }


def successful_runs() -> list[dict[str, int | float]]:
    """
    Build three normalized runs with unequal durations and latencies.

    Returns
    -------
    list[dict[str, int | float]]
        Normalized samples that distinguish medians from pooled statistics.
    """
    # Unequal durations expose accidental pooling or weighted averages.
    samples = []
    for requests, elapsed, mean, p50, p95, p99 in (
        (10, 1, 0.001, 0.0005, 0.002, 0.003),
        (1000, 5, 0.09, 0.08, 0.095, 0.099),
        (100, 1, 0.01, 0.005, 0.02, 0.03),
    ):
        samples.append(
            parse_measurement(
                {
                    "statusCodeDistribution": {"200": requests},
                    "errorDistribution": {},
                    "summary": {"total": elapsed, "average": mean},
                    "latencyPercentiles": {"p50": p50, "p95": p95, "p99": p99},
                },
            ),
        )
    return samples


def locked_server_versions() -> dict[str, str]:
    """
    Read the server versions pinned in the repository lockfile.

    Returns
    -------
    dict[str, str]
        Granian and Uvicorn versions resolved in the repository lockfile.
    """
    with (compare_run.REPO / "uv.lock").open("rb") as stream:
        packages = tomllib.load(stream)["package"]
    return {
        package["name"]: package["version"]
        for package in packages
        if package["name"] in ("granian", "uvicorn")
    }


def chart_report() -> dict[str, Any]:
    """
    Build a synthetic five-framework throughput comparison.

    Returns
    -------
    dict[str, Any]
        Complete report using fixture rates rather than measured performance.
    """
    rates = {
        "fastapi": 17200,
        "orionis-rsgi": 21050,
        "starlette": 29800,
        "litestar": 20900,
        "orionis-asgi": 21100,
    }
    return {
        "settings": {
            "frameworks": list(rates),
            "workers": [3],
            "connections": 100,
            "warmup_seconds": 2,
            "warmup_frameworks": ["orionis-rsgi", "orionis-asgi"],
            "repetitions": 3,
            "duration_seconds": 10,
        },
        "environment": {
            "python": "3.14.8",
            "commit": "abc123456",
            "recorded_at": "2026-10-15T16:00:00+00:00",
            "versions": locked_server_versions(),
        },
        "results": [
            {
                "framework": name,
                "interface": "rsgi" if name == "orionis-rsgi" else "asgi",
                "workers": 3,
                **aggregate_samples(successful_runs()),
                "requests_per_second": rate,
            }
            for name, rate in rates.items()
        ],
    }
