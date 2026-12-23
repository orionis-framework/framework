# ruff: noqa: PT009, PT027
# Use unittest assertions and exercise internal contracts directly.
"""Check lazy Inertia prop contracts through the public constructors."""

import asyncio
import unittest
from unittest.mock import Mock
from orionis.auth.exceptions import AuthorizationException
from orionis.inertia.properties.declarations import (
    always,
    deep_merge,
    defer,
    merge,
    once,
    optional,
)
from orionis.inertia.properties.resolver import resolve_props
from orionis.inertia.properties.selection import InvalidSelector


def _headers(
    only: str = "",
    exclude: str = "",
    *,
    component: str = "Home",
    reset: str = "",
) -> dict[str, str]:
    """Create the client headers independently of the server selector.

    Parameters
    ----------
    only : str, optional
        Comma-separated property paths to include.
    exclude : str, optional
        Comma-separated property paths to omit.
    component : str, optional
        Component targeted by the partial visit.
    reset : str, optional
        Property paths whose merge state should be cleared.

    Returns
    -------
    dict[str, str]
        The partial-visit headers for the supplied selectors.
    """
    return {
        "X-Inertia-Partial-Component": component,
        "X-Inertia-Partial-Data": only,
        "X-Inertia-Partial-Except": exclude,
        "X-Inertia-Reset": reset,
    }


class TestPageProps(unittest.IsolatedAsyncioTestCase):
    """Exercise ordinary, deferred and composable page data."""

    async def testPartialSelectors(self) -> None:
        """Filter declared branches before doing work and preserve shared roots.

        Returns
        -------
        None
            Check root selection and which property producers run.
        """
        excluded = Mock(side_effect=AssertionError)
        selected = Mock(return_value="Ada")
        values, meta = await resolve_props(
            "Home",
            {
                "auth": {"user": selected, "avatar": excluded},
                "rows": excluded,
                "metrics": optional(excluded),
                "errors": always({}),
            },
            _headers("auth,rows", "auth.avatar, rows, errors"),
            shared_keys=("auth.user", "auth.avatar", "errors"),
        )
        self.assertEqual(values, {"auth": {"user": "Ada"}, "errors": {}})
        self.assertEqual(meta["sharedProps"], ["auth", "errors"])
        excluded.assert_not_called()
        selected.assert_called_once_with()

    async def testOptionalAndMismatchedComponent(self) -> None:
        """Ignore partial selection after redirect or when the selectors are empty.

        Returns
        -------
        None
            Check fallback evaluation for empty or mismatched partial visits.
        """
        props = {"user.name": "Ada", "details": optional(lambda: "full")}
        for headers in ({}, _headers(), _headers("details", component="Login")):
            values, meta = await resolve_props("Home", props, headers)
            self.assertEqual(values, {"user": {"name": "Ada"}})
            self.assertEqual(meta, {})
        values, _ = await resolve_props("Home", props, _headers(exclude="user"))
        self.assertEqual(values, {"details": "full"})

    async def testDeferredGroupsAndRescue(self) -> None:
        """Visit only the selected group and announce explicitly rescued failures.

        Returns
        -------
        None
            Verify deferred selection and the list of rescued properties.
        """

        async def summary() -> int:
            """Return asynchronous data.

            Returns
            -------
            int
                The value of the deferred summary property.
            """
            return 42

        failure = Mock(side_effect=TimeoutError)
        props = {
            "line": defer(summary),
            "other": defer(failure, rescue=True),
            "third": defer(merge([{"id": 1}], match_on="id"), group="more"),
        }
        values, meta = await resolve_props("Home", props, {})
        self.assertEqual(values, {})
        failure.assert_not_called()
        self.assertEqual(
            meta["deferredProps"],
            {"default": ["line", "other"], "more": ["third"]},
        )
        self.assertEqual(meta["mergeProps"], ["third"])
        self.assertEqual(meta["matchPropsOn"], ["third.id"])
        values, meta = await resolve_props("Home", props, _headers("line,other"))
        self.assertEqual(values, {"line": 42})
        self.assertEqual(meta, {"rescuedProps": ["other"]})
        failure.assert_called_once_with()

    async def testNeverRescueSecurityOrCancellation(self) -> None:
        """Propagate denials, cancellations and failures without explicit rescue.

        Returns
        -------
        None
            Check propagation of errors that must bypass rescue.
        """
        for exception, rescue in (
            (AuthorizationException, True),
            (PermissionError, True),
            (asyncio.CancelledError, True),
            (ValueError, True),
            (TimeoutError, False),
        ):
            prop = defer(Mock(side_effect=exception), rescue=rescue)
            headers = _headers("field")
            with self.subTest(exception=exception), self.assertRaises(exception):
                await resolve_props("Home", {"field": prop}, headers)

    async def testOnceAndDeferred(self) -> None:
        """Keep descriptors when already remembered and allow forced reloads.

        Returns
        -------
        None
            Check remembered descriptors and explicitly requested reloads.
        """
        data = Mock(return_value=[1])
        props = {"catalog": defer(once(data, key="labels.v2"))}
        headers = {"x-inertia-except-once-props": "labels.v2"}
        values, meta = await resolve_props("Home", props, headers)
        self.assertEqual(values, {})
        self.assertEqual(
            meta,
            {"onceProps": {"labels.v2": {"prop": "catalog", "expiresAt": None}}},
        )
        data.assert_not_called()
        values, _ = await resolve_props("Home", props, _headers("catalog") | headers)
        self.assertEqual(values, {"catalog": [1]})
        data.assert_called_once_with()
        props = {"catalog": once(data, key="labels.v2", fresh=True)}
        values, _ = await resolve_props("Home", props, headers)
        self.assertEqual(values, {"catalog": [1]})
        props = {"catalog": once(data, key="labels.v2", expires_at=1)}
        values, _ = await resolve_props("Home", props, headers)
        self.assertEqual(values, {"catalog": [1]})

    async def testCombinationsAndReset(self) -> None:
        """Emit relative identity paths and remove merge metadata only when reset.

        Returns
        -------
        None
            Verify relative merge paths and the scope of reset requests.
        """
        props = {
            "a": merge({"data": [{"id": 1}]}, path="data", match_on="id"),
            "b": merge(["x"], prepend=True),
            "c": deep_merge({"name": "foo"}),
        }
        _, meta = await resolve_props("Home", props, {})
        self.assertEqual(
            meta,
            {
                "mergeProps": ["a.data"],
                "prependProps": ["b"],
                "matchPropsOn": ["a.data.id"],
                "deepMergeProps": ["c"],
            },
        )
        values, meta = await resolve_props("Home", props, _headers("a,b", reset="a"))
        self.assertEqual(set(values), {"a", "b"})
        self.assertEqual(meta, {"prependProps": ["b"]})

    async def testInvalidPolicy(self) -> None:
        """Reject conflicts before calling any producer.

        Returns
        -------
        None
            Check that policy validation precedes producer execution.
        """
        fail = Mock(side_effect=AssertionError)
        for props in (
            {"a": fail, "a.b": 1},
            {"a.b": 1, "a": {"b": 2}},
            {"a": once(fail, key="test"), "b": once(fail, key="test")},
            {"a": {"__proto__": True}},
        ):
            with self.subTest(props=props), self.assertRaises(ValueError):
                await resolve_props("Home", props, {})
        fail.assert_not_called()
        for wrap in (
            lambda: always(optional(1)),
            lambda: defer(always(1)),
            lambda: deep_merge(merge([])),
        ):
            with self.assertRaises(ValueError):
                wrap()
        missing_id = merge([{"x": 3}], match_on="id")
        with self.assertRaises(ValueError):
            await resolve_props("Home", {"a": missing_id}, {})

    async def testSelectorLimits(self) -> None:
        """Reject pathological requests before evaluating any data.

        Returns
        -------
        None
            Verify rejection of excessive selectors before data access.
        """
        for selector in ("x" * 9000, "x," * 160, "a." * 19 + "x", "..", "__proto__"):
            headers = _headers(selector)
            with self.subTest(only=selector), self.assertRaises(InvalidSelector):
                await resolve_props("Home", {"x": 1}, headers)
