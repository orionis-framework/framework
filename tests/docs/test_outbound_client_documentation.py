# ruff: noqa: PLC0415, PT009
# Keep documentation dependencies optional and use the suite's unittest assertions.
"""
Check the outbound HTTP reference before building the full HTML site.

The model and value renderer use the same documentation system as orionis.sh.
"""

import io
import unittest
from contextlib import redirect_stdout
from importlib.util import find_spec
from pathlib import Path


@unittest.skipUnless(find_spec("pydoctor"), "Install the docs dependency group")
class TestOutboundClientDocumentation(unittest.TestCase):
    """
    Verify documentation coverage and URL-pattern rendering for the HTTP client.

    The check reads the client package from the checkout.
    """

    def testClientModelAndUrlPatternsProduceNoWarnings(self) -> None:
        """
        Build the client model and render its HTTP URL and authority expressions.

        Returns
        -------
        None
            Check that both documentation coverage and value rendering succeed.
        """
        from pydoctor import epydoc2stan
        from pydoctor.options import Options
        from pydoctor.stanutils import flatten
        from resources.docs.pydoctor.system import DocumentationSystem

        source = Path(__file__).resolve().parents[2] / "orionis" / "http" / "client"
        system = DocumentationSystem(
            Options.from_args(["--docformat=numpy", "--privacy=PUBLIC:**"]),
        )
        builder = system.systemBuilder(system)
        diagnostics = io.StringIO()
        with redirect_stdout(diagnostics):
            builder.addModule(source)
            builder.buildModules()
            for name in ("client.urls._HTTP_URL", "client.urls._AUTHORITY"):
                flatten(epydoc2stan.format_constant_value(system.allobjects[name]))
        self.assertEqual(system.violations, 0, diagnostics.getvalue())
