# ruff: noqa: PT009, PT027
# Use unittest assertions and exercise internal contracts directly.
"""Exercise scroll data for paginators and cursor projections."""

from unittest import IsolatedAsyncioTestCase
from orionis.inertia import defer, scroll
from orionis.inertia.properties.resolver import resolve_props
from orionis.orm.collections.paginator import Paginator
from orionis.support.types.collection import Collection


class TestScroll(IsolatedAsyncioTestCase):
    """Check metadata and direction without touching an actual database."""

    async def testOffsetPages(self) -> None:
        """Compute numeric neighbors and default append from a real paginator.

        Returns
        -------
        None
            Check page links and append metadata from the offset paginator.
        """
        for page, previous, following in ((1, None, 2), (2, 1, 3), (3, 2, None)):
            value = Paginator(
                Collection([{"id": page}]),
                total=3,
                page=page,
                per_page=1,
            )
            props, meta = await resolve_props(
                "Home",
                {"people": scroll(value, match_on="id")},
                {},
            )
            self.assertEqual(props["people"]["data"], [{"id": page}])
            self.assertEqual(meta["mergeProps"], ["people.data"])
            self.assertEqual(meta["matchPropsOn"], ["people.data.id"])
            self.assertEqual(
                meta["scrollProps"]["people"],
                {
                    "pageName": "page",
                    "currentPage": page,
                    "previousPage": previous,
                    "nextPage": following,
                    "reset": False,
                },
            )

    async def testCursorAndReset(self) -> None:
        """Resolve cursor envelopes and preserve a second scroll after resetting one.

        Returns
        -------
        None
            Verify that resetting one scroll leaves the other cursor intact.
        """
        envelope = {
            "data": [{"id": 1}],
            "currentPage": "now",
            "previousPage": None,
            "nextPage": "after",
        }
        props = {
            "a": scroll(envelope),
            "b": defer(scroll(envelope, page_name="second")),
        }
        _, meta = await resolve_props("Home", props, {})
        self.assertEqual(set(meta["scrollProps"]), {"a"})
        headers = {
            "X-Inertia-Partial-Component": "Home",
            "X-Inertia-Partial-Data": "a,b",
            "X-Inertia-Infinite-Scroll-Merge-Intent": "prepend",
            "X-Inertia-Reset": "a",
        }
        _, meta = await resolve_props("Home", props, headers)
        self.assertTrue(meta["scrollProps"]["a"]["reset"])
        self.assertEqual(meta["scrollProps"]["b"]["nextPage"], "after")
        self.assertEqual(meta["scrollProps"]["b"]["pageName"], "second")
        self.assertEqual(meta["prependProps"], ["b.data"])
        self.assertNotIn("mergeProps", meta)

    async def testInvalidEnvelope(self) -> None:
        """Require a collection and explicit page metadata.

        Returns
        -------
        None
            Check that incomplete pagination data is rejected.
        """
        for value in ({}, {"data": [], "currentPage": True}, ["record"]):
            records = scroll(value)
            with self.assertRaises((ValueError, TypeError)):
                await resolve_props("Home", {"records": records}, {})
