# ruff: noqa: PLR2004, PT009, PT027, S102, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Use explicit process arguments or locally constructed execution fixtures.
"""Exercise ``BootstrapEditor``."""

from __future__ import annotations
import ast
import codecs
import io
import tokenize
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import call as mock_call, patch
from orionis.console.commands.bootstrap._editor import (
    BootstrapEditError,
    BootstrapEditor,
)


class TestBootstrapEditor(TestCase):
    """Test ``BootstrapEditor``."""

    def setUp(self) -> None:
        """
        Create an isolated application bootstrap with a canonical root.

        Returns
        -------
        None
            Store temporary application paths and register cleanup.
        """
        # Isolate each test from project files and other test runs.
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name).resolve()
        self.path = self.base / "bootstrap" / "app.py"
        self.path.parent.mkdir()

    def editor(self, source: str) -> BootstrapEditor:
        """
        Create an editor for the supplied bootstrap source.

        Parameters
        ----------
        source : str
            Python bootstrap source to write to the fixture.

        Returns
        -------
        BootstrapEditor
            Return an editor bound to the temporary application.
        """
        # Write the fixture before loading its original source.
        self.path.write_bytes(source.encode("utf-8"))
        return BootstrapEditor(self.path, self.base)

    def assertValid(self, source: str) -> None:
        """
        Compile generated source to validate Python syntax.

        Parameters
        ----------
        source : str
            Generated Python source to compile.

        Returns
        -------
        None
            Complete compilation without returning a value.
        """
        # Validate syntax without executing the generated module.
        compile(source, str(self.path), "exec")

    def testAddsEachRoutingContextAndPreservesExistingArguments(self) -> None:
        """
        Add each route context while retaining existing arguments.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        for context in ("api", "ai", "console", "web", "websocket"):
            with self.subTest(context=context):
                source = (
                    "from orionis import Application\n"
                    "app = Application()\n"
                    "# Keep health and this comment.\n"
                    "app.withRouting(\n"
                    "    health='/up',  # Keep this endpoint.\n"
                    ")\n"
                    "app.create()\n"
                )
                editor = self.editor(source)
                result = editor.routing(context, self.base / "custom" / f"{context}.py")
                self.assertValid(result)
                self.assertIn("health='/up',  # Keep this endpoint.\n", result)
                editor.commit(result)
                unchanged = BootstrapEditor(self.path, self.base)
                self.assertIsNone(unchanged.routing(context, self.base / "ignored.py"))
                self.assertEqual(
                    unchanged.routePaths(context),
                    [f"custom/{context}.py"],
                )

    def testAddsMissingCommaWithoutLosingComment(self) -> None:
        """
        Add a missing argument comma while preserving its comment.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\napp.withRouting(\n    health='/up'  # health\n)\n",
        )
        result = editor.routing("api", self.base / "routes/api.py")
        self.assertIn("health='/up',  # health", result)
        self.assertValid(result)

    def testGroupedFinalArgumentsKeepTheirOriginalType(self) -> None:
        """
        Place new commas outside grouping parentheses and preserve values.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        for argument, context in (
            ('health=("/up")', "api"),
            ('(("custom/api.py"))', "ai"),
        ):
            with self.subTest(argument=argument):
                editor = self.editor(
                    "app = Application()\napp.withRouting(\n"
                    f"    {argument}  # Keep\n)\n",
                )
                result = editor.routing(context, self.base / f"routes/{context}.py")
                calls = [
                    node
                    for node in ast.walk(ast.parse(result))
                    if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "withRouting"
                ]
                call = calls[0]
                value = call.args[0] if call.args else call.keywords[0].value
                self.assertIsInstance(value, ast.Constant)
                self.assertIn(f"{argument},  # Keep", result)

    def testSingleLineEmptyExistingTrailingCommaAndPositionalCalls(
        self,
    ) -> None:
        """
        Preserve empty, positional, and trailing comma call styles.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        for call in (
            "app.withRouting()",
            "app.withRouting(health='/up')",
            "app.withRouting(health='/up',)",
            "app.withRouting(None, None, None, '/up')",
        ):
            with self.subTest(call=call):
                editor = self.editor(f"app = Application()\n{call}\n")
                result = editor.routing("websocket", self.base / "routes/ws.py")
                self.assertValid(result)
                self.assertIn('websocket="routes/ws.py"', result)

    def testReplacesDisabledContextsOnly(self) -> None:
        """
        Replace disabled route contexts without changing other arguments.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        for value in ("None", "''", "[]", "()"):
            with self.subTest(value=value):
                editor = self.editor(
                    "app = Application()\n"
                    f"app.withRouting(api={value}, health='/up')\n",
                )
                result = editor.routing("api", self.base / "routes/api.py")
                self.assertIn('api="routes/api.py"', result)
                self.assertIn("health='/up'", result)
                self.assertValid(result)

    def testUpdatesADisabledPositionalContext(self) -> None:
        """
        Enable a disabled positional route context without changing its peers.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\n"
            "app.withRouting(None, 'custom/web.py', health='/up')"
            "\n",
        )
        result = editor.routing("api", self.base / "routes/api.py")
        self.assertIn(
            "withRouting(\"routes/api.py\", 'custom/web.py', health='/up')",
            result,
        )

    def testPreservesLiteralAndDynamicCustomPaths(self) -> None:
        """
        Preserve custom route paths expressed as literals or dynamic values.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        values = [
            "'custom/api.py'",
            "['first.py', 'second.py']",
            "custom_routes",
            "choose_routes()",
        ]
        for value in values:
            with self.subTest(value=value):
                editor = self.editor(
                    f"app = Application()\napp.withRouting(api={value})\n",
                )
                self.assertIsNone(editor.routing("api", self.base / "routes/api.py"))
                self.assertEqual(self.path.read_bytes(), editor._original)

    def testReadsStaticPathsAndReportsDynamicValues(self) -> None:
        """
        Read static route paths and identify unresolved dynamic values.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\n"
            "app.withRouting(api=['a.py', 'b.py'], ai=settings.ai"
            ")\n",
        )
        self.assertEqual(editor.routePaths("api"), ["a.py", "b.py"])
        self.assertIsNone(editor.routePaths("ai"))
        self.assertEqual(editor.routePaths("console"), [])

    def testExpandedRoutingReportsDynamicPaths(self) -> None:
        """
        Defer expanded route dictionaries to the application's loaded values.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("app = Application()\napp.withRouting(**ROUTES)\n")
        self.assertIsNone(editor.routePaths("api"))
        self.assertIsNone(
            editor.routing(
                "api",
                self.base / "custom/api.py",
                registered=True,
            ),
        )
        with self.assertRaises(BootstrapEditError):
            editor.routing("api", self.base / "custom/api.py")

    def testExplicitDisabledContextIsNotAnUnresolvedExpansion(self) -> None:
        """
        Keep explicit None arguments separate from missing expanded contexts.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\napp.withRouting(api=None, **ROUTES)\n",
        )
        self.assertEqual(editor.routePaths("api"), [])

    def testMultipleEffectivePathsAreRegisteredTogether(self) -> None:
        """
        Retain every configured route file when adding a missing argument.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("app = Application()\napp.withRouting(health='/up')\n")
        result = editor.routing(
            "api",
            [self.base / "custom/one.py", self.base / "custom/two.py"],
        )
        editor.commit(result)
        updated = BootstrapEditor(self.path, self.base)
        self.assertEqual(updated.routePaths("api"), ["custom/one.py", "custom/two.py"])
        self.assertTrue(updated.hasRouting)

    def testGeneratedRouteLiteralsUseDoubleQuotes(self) -> None:
        """
        Use double quotes for every inserted routing string literal.

        Returns
        -------
        None
            Complete quote, path-value, and idempotence assertions.
        """
        # Check replacement, appended, list, and newly created registrations.
        for call in (
            "",
            "app.withRouting()\n",
            'app.withRouting(health="/up")\n',
            'app.withRouting(\n    health="/up",\n)\n',
            'app.withRouting(None, health="/up")\n',
        ):
            for multiple in (False, True):
                with self.subTest(call=call, multiple=multiple):
                    editor = self.editor(f"app = Application()\n{call}app.create()\n")
                    paths = [self.base / "routes/one.py", self.base / "routes/two.py"]
                    result = editor.routing("api", paths if multiple else paths[0])
                    tokens = tokenize.generate_tokens(io.StringIO(result).readline)
                    literals = [
                        token.string
                        for token in tokens
                        if token.type == tokenize.STRING
                    ]
                    self.assertTrue(literals)
                    self.assertTrue(all(value.startswith('"') for value in literals))
                    editor.commit(result)
                    updated = BootstrapEditor(self.path, self.base)
                    expected = ["routes/one.py", "routes/two.py"]
                    self.assertEqual(
                        updated.routePaths("api"),
                        expected if multiple else expected[:1],
                    )
                    self.assertIsNone(updated.routing("api", paths))

    def testEscapedPathsPreserveSourceEncodingAndLiteralValues(self) -> None:
        """
        Preserve special path characters under source coding cookies and BOMs.

        Returns
        -------
        None
            Complete literal round-trip and source-metadata assertions.
        """
        # Escape Unicode separators, quotes, and control characters safely.
        paths = [
            self.base / "routes" / 'café\'s "route"\n\t\u2028.py',
            self.base / "routes" / "back\\slash.py",
        ]
        source = "app = Application()\napp.create()\n"
        for content in (
            ("# coding: latin-1\n# café\n" + source).encode("latin-1"),
            codecs.BOM_UTF8 + ("# café\n" + source).encode("utf-8"),
        ):
            with self.subTest(content=content):
                self.path.write_bytes(content)
                editor = BootstrapEditor(self.path, self.base)
                result = editor.routing("api", paths)
                editor.commit(result)
                updated = BootstrapEditor(self.path, self.base)
                self.assertEqual(
                    updated.routePaths("api"),
                    [
                        path.resolve().relative_to(self.base).as_posix()
                        for path in paths
                    ],
                )
                header = content.split(b"app =", 1)[0]
                self.assertTrue(self.path.read_bytes().startswith(header))
                self.assertIsNone(updated.routing("api", paths))

    def testReportsMissingDirectRoutingRegistration(self) -> None:
        """
        Expose whether the source contains a directly editable route call.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("app = Application()\nconfigure(app)\napp.create()\n")
        self.assertFalse(editor.hasRouting)

    def testMissingRegistrationPrecedesCreateAndKeepsItsComment(self) -> None:
        """
        Insert missing routing before creation and retain its leading comment.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\n"
            "app.withPaths(paths)\n"
            "# Initialize here.\n"
            "app.create()\n",
        )
        result = editor.routing("api", self.base / "routes/api.py")
        self.assertIn(
            (
                "app.withPaths(paths)\n"
                'app.withRouting(api="routes/api.py")\n'
                "\n"
                "# Initialize here.\n"
                "app.create()"
            ),
            result,
        )
        self.assertValid(result)

    def testChainedCreationRegistersRoutesBeforeCreate(self) -> None:
        """
        Insert routing before a chained application initialization.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = (\n    Application().withProviders(Provider)\n    .create()\n)\n",
        )
        result = editor.routing("console", self.base / "routes/console.py")
        self.assertIn(
            (
                '.withProviders(Provider).withRouting(console="routes'
                '/console.py")\n'
                "    .create()"
            ),
            result,
        )
        self.assertValid(result)

    def testOnlyEffectiveLastRoutingRegistrationIsUpdated(self) -> None:
        """
        Update the final routing call while preserving earlier calls.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\n"
            "app.withRouting(api='old.py')\n"
            "app.withRouting(health='/up')\n"
            "app.create()\n",
        )
        result = editor.routing("api", self.base / "routes/new.py")
        self.assertIn("app.withRouting(api='old.py')", result)
        self.assertIn("app.withRouting(health='/up', api=\"routes/new.py\")", result)

    def testAliasApplicationAndFactoryReturnAreSupported(self) -> None:
        """
        Support application import aliases and factory return registration.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "from orionis import Application as Orionis\n"
            "def build():\n"
            "    application = Orionis()\n"
            "    application.withProviders(Provider)\n"
            "    return application.create()\n"
            "app = build()\n",
        )
        result = editor.routing("ai", self.base / "routes/ai.py")
        self.assertIn(
            (
                '    application.withRouting(ai="routes/ai.py")\n'
                "\n"
                "    return application.create()"
            ),
            result,
        )
        self.assertValid(result)

    def testModuleApplicationImportIsSupported(self) -> None:
        """
        Support application construction through an imported module alias.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "import orionis as framework\n"
            "app = framework.Application()\napp.create()\n",
        )
        self.assertValid(editor.routing("web", self.base / "routes/web.py"))

    def testUnrelatedNestedBuilderCallsDoNotBecomeApplicationCreate(
        self,
    ) -> None:
        """
        Ignore create calls passed as constructor arguments.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("app = Application(cache=cache.create())\napp.create()\n")
        result = editor.routing("api", self.base / "routes/api.py")
        self.assertIn("cache=cache.create()", result)
        self.assertLess(result.index("withRouting"), result.rindex("app.create()"))

    def testLifespanAddsImportAndCallbackOnceBeforeCreate(self) -> None:
        """
        Import and register lifespan callbacks exactly once before creation.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            '"""Bootstrap documentation."""\n'
            "from __future__ import annotations\n"
            "from orionis import Application\n"
            "app = Application()\n"
            "# Boot application.\n"
            "app.create()\n",
        )
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertValid(result)
        self.assertTrue(
            result.startswith(
                '"""Bootstrap documentation."""\nfrom __future__ import annotations\n',
            ),
        )
        self.assertEqual(
            result.count("from bootstrap.lifespan import register_lifespan_callbacks"),
            1,
        )
        self.assertLess(
            result.index("register_lifespan_callbacks(app)"),
            result.index("# Boot application."),
        )
        editor.commit(result)
        self.assertIsNone(
            BootstrapEditor(self.path, self.base).lifespan(
                self.base / "bootstrap/lifespan.py",
            ),
        )

    def testLifespanImportExtendsExistingGroupWithoutBlankLines(self) -> None:
        """
        Extend multiline imports while preserving groups and attached comments.

        Returns
        -------
        None
            Complete import-layout and bootstrap-syntax assertions.
        """
        # Retain headers, grouping, inline comments, and application comments.
        source = (
            "#!/usr/bin/env python\n"
            "# coding: utf-8\n"
            '"""Bootstrap documentation."""\n'
            "from __future__ import annotations\n"
            "\n"
            "from orionis import Application\n"
            "\n"
            "# Keep local imports together.\n"
            "from app.providers import (\n"
            "    Provider,\n"
            ")  # Provider registration.\n"
            "\n"
            "# Construct the configured application.\n"
            "app = Application()\n"
            "app.create()\n"
        )
        editor = self.editor(source)
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        imported = "from bootstrap.lifespan import register_lifespan_callbacks\n"
        self.assertIn(
            ")  # Provider registration.\n"
            + imported
            + "\n# Construct the configured application.\n",
            result,
        )
        self.assertTrue(result.startswith(source[: source.index("# Keep local")]))
        self.assertValid(result)

    def testFactoryLifespanImportExtendsLocalImportGroup(self) -> None:
        """
        Extend factory imports without separating them or moving module imports.

        Returns
        -------
        None
            Complete local-scope, comment, and indentation assertions.
        """
        # Append to local imports before intervening factory preparation.
        editor = self.editor(
            "from orionis import Application\n"
            "\n"
            "def build():\n"
            '    """Build the application."""\n'
            "    from app.providers import (\n"
            "        Provider,\n"
            "    )  # Preserve provider imports.\n"
            "\n"
            "    prepare(Provider)\n"
            "    # Preserve the application comment.\n"
            "    app = Application()\n"
            "    return app.create()\n",
        )
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertIn(
            "    )  # Preserve provider imports.\n"
            "    from bootstrap.lifespan import register_lifespan_callbacks\n"
            "\n    prepare(Provider)\n",
            result,
        )
        self.assertIn(
            "    # Preserve the application comment.\n    app = Application()",
            result,
        )
        self.assertValid(result)

    def testLifespanImportPreservesHeadersWithoutExistingImports(self) -> None:
        """
        Preserve coding cookies and shebangs when adding the first import.

        Returns
        -------
        None
            Complete header-preservation and import-placement assertions.
        """
        # Keep encoding declarations in Python's first two physical lines.
        header = "#!/usr/bin/env python\n# coding: latin-1\n# café\n"
        self.path.write_bytes(
            (header + "app = Application()\napp.create()\n").encode("latin-1"),
        )
        editor = BootstrapEditor(self.path, self.base)
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        editor.commit(result)
        self.assertTrue(self.path.read_bytes().startswith(header.encode("latin-1")))
        self.assertIn(
            "from bootstrap.lifespan import register_lifespan_callbacks\n\napp =",
            result,
        )

    def testLifespanImportFollowsDocstringsAndFutureImports(self) -> None:
        """
        Keep callback imports after module docstrings and future declarations.

        Returns
        -------
        None
            Complete future-import ordering and valid-syntax assertions.
        """
        # Preserve Python's required future-import location.
        header = '"""Bootstrap documentation."""\nfrom __future__ import annotations\n'
        editor = self.editor(header + "\napp = Application()\napp.create()\n")
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertTrue(
            result.startswith(
                header
                + "\nfrom bootstrap.lifespan import register_lifespan_callbacks\n",
            ),
        )
        self.assertValid(result)

    def testLifespanSplitsTerminalChainedCreatePreservingBuilder(self) -> None:
        """
        Split terminal creation to register callbacks after builder setup.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "from orionis import Application\n"
            "app = (\n"
            "    Application()\n"
            "    .withRouting(health='/up')\n"
            "    .withProviders(Provider)\n"
            "    .create()\n"
            ")\n",
        )
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertValid(result)
        self.assertIn(".withProviders(Provider)", result)
        self.assertLess(
            result.index("app = ("),
            result.index("register_lifespan_callbacks(app)"),
        )
        self.assertLess(
            result.index("register_lifespan_callbacks(app)"),
            result.index("app.create()"),
        )

    def testFactoryReusesModuleLevelLifespanAlias(self) -> None:
        """
        Reuse an existing module-level lifespan callback alias inside factories.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "from bootstrap.lifespan import register_lifespan_cal"
            "lbacks as callbacks\n"
            "def build():\n"
            "    app = Application()\n"
            "    callbacks(app)\n"
            "    return app.create()\n",
        )
        self.assertIsNone(editor.lifespan(self.base / "bootstrap/lifespan.py"))

    def testLifespanRecognizesModuleAliasCall(self) -> None:
        """
        Recognize existing lifespan registration through a module alias.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "import bootstrap.lifespan as lifecycle\n"
            "app = Application()\n"
            "lifecycle.register_lifespan_callbacks(app)\n"
            "app.create()\n",
        )
        self.assertIsNone(editor.lifespan(self.base / "bootstrap/lifespan.py"))

    def testRelativeAndPackageImportsRemainIdempotent(self) -> None:
        """
        Recognize relative callback imports and package module aliases.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        for imported, callback in (
            (
                "from .lifespan import register_lifespan_callbacks as callbacks",
                "callbacks",
            ),
            (
                "from bootstrap import lifespan as lifecycle",
                "lifecycle.register_lifespan_callbacks",
            ),
        ):
            with self.subTest(imported=imported):
                source = (
                    f"{imported}\napp = Application()\n{callback}(app)\napp.create()\n"
                )
                editor = self.editor(source)
                self.assertIsNone(editor.lifespan(self.base / "bootstrap/lifespan.py"))

    def testConditionalImportDoesNotSupplyTheNewRegistration(self) -> None:
        """
        Import an executable callback instead of reusing TYPE_CHECKING imports.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "if TYPE_CHECKING:\n"
            "    from bootstrap.lifespan import register_lifespan_callbacks\n"
            "app = Application()\napp.create()\n",
        )
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertIn("_orionis_lifespan_1(app)", result)
        self.assertValid(result)

    def testLateImportDoesNotGetCalledBeforeItIsBound(self) -> None:
        """
        Use a new import when the existing callback import follows create.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\napp.create()\n"
            "from bootstrap.lifespan import register_lifespan_callbacks\n",
        )
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertIn("_orionis_lifespan_1(app)", result)
        self.assertLess(
            result.index("_orionis_lifespan_1(app)"),
            result.index("app.create()"),
        )

    def testLifespanUsesExistingImportAliasWhenCallIsMissing(self) -> None:
        """
        Reuse a callback import alias when inserting missing registration.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "from bootstrap.lifespan import register_lifespan_cal"
            "lbacks as callbacks\n"
            "app = Application()\n"
            "app.create()\n",
        )
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertIn("callbacks(app)", result)
        self.assertEqual(result.count("from bootstrap.lifespan"), 1)

    def testKeywordCallbackArgumentIsNotDuplicated(self) -> None:
        """
        Recognize explicit keyword application arguments in existing calls.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "from bootstrap.lifespan import register_lifespan_callbacks\n"
            "app = Application()\nregister_lifespan_callbacks(app=app)\napp.create()\n",
        )
        self.assertIsNone(editor.lifespan(self.base / "bootstrap/lifespan.py"))

    def testCustomRegistrationIsPreserved(self) -> None:
        """
        Preserve custom lifespan callback registration.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "from project.callbacks import register_lifespan_call"
            "backs as custom_callbacks\n"
            "app = Application()\n"
            "custom_callbacks(app)\n"
            "app.create()\n",
        )
        self.assertIsNone(editor.lifespan(self.base / "bootstrap/lifespan.py"))

    def testLifespanNameCollisionGetsAFreshAlias(self) -> None:
        """
        Choose a fresh lifespan callback alias when the default name is bound.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "from other import register_lifespan_callbacks\n"
            "app = Application()\n"
            "app.create()\n",
        )
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertIn("from other import register_lifespan_callbacks", result)
        self.assertIn(
            (
                "from bootstrap.lifespan import register_lifespan_cal"
                "lbacks as _orionis_lifespan_1"
            ),
            result,
        )
        self.assertIn("_orionis_lifespan_1(app)", result)
        self.assertValid(result)

    def testFactoryLifespanImportAndRegistrationKeepIndentation(self) -> None:
        """
        Preserve factory indentation when importing and registering callbacks.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("def build():\n    app = Application()\n    return app\n")
        result = editor.lifespan(self.base / "bootstrap/lifespan.py")
        self.assertIn(
            "    from bootstrap.lifespan import register_lifespan_callbacks",
            result,
        )
        self.assertIn("    register_lifespan_callbacks(app)", result)
        self.assertValid(result)

    def testUtf8ColumnsAndCommentsArePreserved(self) -> None:
        """
        Preserve Unicode text and comments while locating AST source columns.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\napp.withRouting(health='/salud/ñ')  # español\n",
        )
        result = editor.routing("api", self.base / "routes/api.py")
        self.assertIn("health='/salud/ñ', api=\"routes/api.py\")  # español", result)
        self.assertValid(result)

    def testEncodingBomAndCrlfArePreservedOnCommit(self) -> None:
        """
        Preserve the original BOM and CRLF newlines when committing edits.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        source = "# español\r\napp = Application()\r\napp.create()\r\n"
        self.path.write_bytes(codecs.BOM_UTF8 + source.encode("utf-8"))
        editor = BootstrapEditor(self.path, self.base)
        editor.commit(editor.routing("api", self.base / "routes/api.py"))
        content = self.path.read_bytes()
        self.assertTrue(content.startswith(codecs.BOM_UTF8))
        self.assertEqual(content.count(b"\n"), content.count(b"\r\n"))
        self.assertIn("# español".encode(), content)

    def testNonUtf8CodingCookieIsPreserved(self) -> None:
        """
        Preserve a non-UTF-8 coding cookie and its encoded source content.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        self.path.write_bytes(
            "# coding: latin-1\n# café\napp = Application()\napp.create()\n".encode(
                "latin-1",
            ),
        )
        editor = BootstrapEditor(self.path, self.base)
        editor.commit(editor.routing("api", self.base / "routes/api.py"))
        self.assertIn("# café".encode("latin-1"), self.path.read_bytes())

    def testCommitRetriesTransientWindowsReplacementFailures(self) -> None:
        """
        Publish the staged source after transient Windows file locks clear.

        Returns
        -------
        None
            Verify bounded backoff, atomic publication, and temporary cleanup.
        """
        original_replace = Path.replace
        replacements: list[Path] = []
        error = PermissionError(13, "File is temporarily locked")

        def replace_after_unlock(source: Path, target: Path) -> Path:
            """Publish the same staging file after five sharing failures.

            Parameters
            ----------
            source : Path
                Staged file to publish after the lock is released.
            target : Path
                Final path for the published file.

            Returns
            -------
            Path
                The published path when the sixth replacement attempt succeeds.
            """
            replacements.append(source)
            if len(replacements) < 6:
                raise error
            return original_replace(source, target)

        for winerror in (5, 32, 33):
            with self.subTest(winerror=winerror):
                editor = self.editor("app = Application()\napp.create()\n")
                result = editor.routing("api", self.base / "routes/api.py")
                error.winerror = winerror
                replacements.clear()
                with (
                    patch.object(Path, "replace", new=replace_after_unlock),
                    patch("orionis.console.commands.bootstrap._editor.sleep") as wait,
                ):
                    self.assertTrue(editor.commit(result))
                self.assertEqual(len(replacements), 6)
                self.assertEqual(len(set(replacements)), 1)
                self.assertEqual(
                    wait.call_args_list,
                    [mock_call(delay) for delay in (0.005, 0.01, 0.02, 0.04, 0.08)],
                )
                self.assertEqual(self.path.read_bytes().decode(editor.encoding), result)
                self.assertEqual(list(self.path.parent.glob(".bootstrap-*")), [])

    def testCommitReportsPersistentWindowsReplacementFailures(self) -> None:
        """
        Propagate a persistent Windows lock after the retry budget is exhausted.

        Returns
        -------
        None
            Verify the original source and exception survive failed publication.
        """
        editor = self.editor("app = Application()\napp.create()\n")
        original = self.path.read_bytes()
        result = editor.routing("api", self.base / "routes/api.py")
        error = PermissionError(13, "File remains locked")
        error.winerror = 5
        with (
            patch.object(Path, "replace", side_effect=error) as replace,
            patch("orionis.console.commands.bootstrap._editor.sleep") as wait,
            self.assertRaises(PermissionError) as raised,
        ):
            editor.commit(result)
        self.assertIs(raised.exception, error)
        self.assertEqual(replace.call_count, 6)
        self.assertEqual(
            wait.call_args_list,
            [mock_call(delay) for delay in (0.005, 0.01, 0.02, 0.04, 0.08)],
        )
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.glob(".bootstrap-*")), [])

    def testCommitDoesNotRetryOtherReplacementErrors(self) -> None:
        """
        Propagate non-Windows and unsupported replacement errors immediately.

        Returns
        -------
        None
            Verify failures preserve original source without retries or staging.
        """
        protected = PermissionError(13, "Write-protected file")
        protected.winerror = 19
        for error in (
            PermissionError(13, "Access denied"),
            protected,
            FileNotFoundError("Destination is missing"),
        ):
            with self.subTest(error=error):
                editor = self.editor("app = Application()\napp.create()\n")
                original = self.path.read_bytes()
                result = editor.routing("api", self.base / "routes/api.py")
                with (
                    patch.object(Path, "replace", side_effect=error) as replace,
                    patch("orionis.console.commands.bootstrap._editor.sleep") as wait,
                    self.assertRaises(type(error)) as raised,
                ):
                    editor.commit(result)
                self.assertIs(raised.exception, error)
                replace.assert_called_once()
                wait.assert_not_called()
                self.assertEqual(self.path.read_bytes(), original)
                self.assertEqual(list(self.path.parent.glob(".bootstrap-*")), [])

    def testCommitPreservesConcurrentChangesBetweenReplacementAttempts(
        self,
    ) -> None:
        """
        Refuse to overwrite source changed while waiting for a Windows file lock.

        Returns
        -------
        None
            Verify each replacement attempt checks for concurrent source edits.
        """
        editor = self.editor("app = Application()\napp.create()\n")
        result = editor.routing("api", self.base / "routes/api.py")
        changed = b"# Developer changed this file.\n"
        error = PermissionError(13, "File is temporarily locked")
        error.winerror = 32
        with (
            patch.object(Path, "replace", side_effect=error) as replace,
            patch(
                "orionis.console.commands.bootstrap._editor.sleep",
                side_effect=lambda _: self.path.write_bytes(changed),
            ) as wait,
            self.assertRaises(BootstrapEditError),
        ):
            editor.commit(result)
        replace.assert_called_once()
        wait.assert_called_once_with(0.005)
        self.assertEqual(self.path.read_bytes(), changed)
        self.assertEqual(list(self.path.parent.glob(".bootstrap-*")), [])

    def testSecondCommitIsSkippedAndConcurrentChangesArePreserved(
        self,
    ) -> None:
        """
        Preserve edits made by the developer after planning.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("app = Application()\napp.create()\n")
        result = editor.routing("api", self.base / "routes/api.py")
        self.path.write_text("# Developer changed this file.\n", encoding="utf-8")
        with self.assertRaises(BootstrapEditError):
            editor.commit(result)
        self.assertEqual(self.path.read_text(), "# Developer changed this file.\n")
        self.assertEqual(list(self.path.parent.glob(".bootstrap-*")), [])

    def testMissingFinalNewlineIsHandled(self) -> None:
        """
        Insert routing after source that lacks a final newline.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("app = Application()")
        result = editor.routing("console", self.base / "routes/console.py")
        self.assertValid(result)
        self.assertIn("Application()\n", result)

    def testAmbiguousOrConditionalApplicationIsRejected(self) -> None:
        """
        Reject ambiguous or conditional application construction.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        for source in (
            "one = Application()\ntwo = Application()\n",
            "if enabled:\n    app = Application()\n",
            "app = Application()\napp = unknown()\n",
        ):
            with self.subTest(source=source), self.assertRaises(BootstrapEditError):
                self.editor(source)

    def testConditionalRegistrationAndDynamicKwargsFailWithoutWrites(
        self,
    ) -> None:
        """
        Reject ambiguous routing calls before writing anything.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        for source in (
            "app = Application()\nif enabled:\n    app.withRouting()\n",
            "app = Application()\napp.withRouting(**settings)\n",
            "app = Application()\napp.withRouting(*settings)\n",
        ):
            with self.subTest(source=source):
                editor = self.editor(source)
                with self.assertRaises(BootstrapEditError):
                    editor.routing("api", self.base / "routes/api.py")
                self.assertEqual(self.path.read_text(), source)

    def testRoutingAfterCreateIsRejected(self) -> None:
        """
        Reject routing configuration after application creation.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "app = Application()\napp.create()\napp.withRouting(health='/up')\n",
        )
        with self.assertRaises(BootstrapEditError):
            editor.routing("api", self.base / "routes/api.py")

    def testLaterHelperRoutingIsRejectedBeforeAnyWrite(self) -> None:
        """
        Prevent helper routing from overwriting a newly inserted context.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        for invocation in ("configure(app)", "configure(application=app)"):
            with self.subTest(invocation=invocation):
                source = (
                    "def configure(application):\n"
                    "    application.withRouting(web='routes/web.py', health='/up')\n"
                    "app = Application()\n"
                    "app.withRouting(web='routes/web.py', health='/up')\n"
                    f"{invocation}\napp.create()\n"
                )
                editor = self.editor(source)
                with self.assertRaisesRegex(BootstrapEditError, "Helper configure"):
                    editor.routing("api", self.base / "routes/api.py")
                self.assertEqual(self.path.read_text(), source)

    def testOuterHelperRunsAfterItsRoutingArgument(self) -> None:
        """
        Account for Python argument evaluation when a helper encloses routing.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def configure(application):\n"
            "    application.withRouting(web='routes/web.py')\n"
            "app = Application()\n"
            "configure(app.withRouting(health='/up'))\napp.create()\n",
        )
        with self.assertRaisesRegex(BootstrapEditError, "Helper configure"):
            editor.routing("api", self.base / "routes/api.py")

    def testHelperAliasesCannotHideRoutingReplacement(self) -> None:
        """
        Reject later helper routing through aliases of the application.

        Returns
        -------
        None
            Preserve the original source when an alias can replace routing.
        """
        for binding in (
            "    alias = application\n",
            "    alias: object = application\n",
            "    saved = application\n    alias = saved\n    application = other\n",
            (
                "    saved = other\n"
                "    for item in items:\n"
                "        alias = saved\n"
                "        saved = application\n"
            ),
        ):
            with self.subTest(binding=binding):
                source = (
                    "def configure(application):\n"
                    f"{binding}"
                    "    alias.withRouting(web='routes/web.py')\n"
                    "app = Application()\napp.withRouting(health='/up')\n"
                    "configure(app)\napp.create()\n"
                )
                editor = self.editor(source)
                with self.assertRaisesRegex(BootstrapEditError, "Helper configure"):
                    editor.routing("api", self.base / "routes/api.py")
                self.assertEqual(self.path.read_text(), source)

    def testRegisteredExpansionDoesNotBypassHelperGuard(self) -> None:
        """
        Run source safety checks even when runtime confirms an expanded route.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def configure(application):\n"
            "    application.withRouting(web='routes/web.py')\n"
            "app = Application()\napp.withRouting(**ROUTES)\n"
            "configure(app)\napp.create()\n",
        )
        with self.assertRaisesRegex(BootstrapEditError, "Helper configure"):
            editor.routing("api", self.base / "routes/api.py", registered=True)

    def testHelperRoutingBeforeTheSelectedCallIsSafe(self) -> None:
        """
        Edit the final direct call when it follows helper configuration.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def configure(application):\n"
            "    application.withRouting(web='routes/web.py')\n"
            "app = Application()\nconfigure(app)\n"
            "app.withRouting(web='routes/web.py', health='/up')\napp.create()\n",
        )
        self.assertValid(editor.routing("api", self.base / "routes/api.py"))

    def testHelperCalledWithAnotherReceiverIsSafe(self) -> None:
        """
        Ignore mutations of an object other than the selected application.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def configure(application):\n"
            "    application.withRouting(web='routes/web.py')\n"
            "app = Application()\napp.withRouting(health='/up')\n"
            "configure(other)\napp.create()\n",
        )
        self.assertValid(editor.routing("api", self.base / "routes/api.py"))

    def testLifespanHelperDoesNotPreventRouteRegistration(self) -> None:
        """
        Accept ordinary callback helpers that only register lifespan events.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def register_lifespan_callbacks(application):\n"
            "    application.on(event, callback)\n"
            "app = Application()\napp.withRouting(health='/up')\n"
            "register_lifespan_callbacks(app)\napp.create()\n",
        )
        self.assertValid(editor.routing("api", self.base / "routes/api.py"))

    def testFactoryHelperRoutingIsRejected(self) -> None:
        """
        Bind factory application names to module helper parameters.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def configure(application):\n"
            "    application.withRouting(web='routes/web.py')\n"
            "def build():\n"
            "    instance = Application()\n"
            "    instance.withRouting(health='/up')\n"
            "    configure(application=instance)\n"
            "    return instance.create()\n",
        )
        with self.assertRaisesRegex(BootstrapEditError, "Helper configure"):
            editor.routing("api", self.base / "routes/api.py")

    def testHelperClosureOverTheApplicationIsRejected(self) -> None:
        """
        Recognize helper routing through a local application closure.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def build():\n"
            "    instance = Application()\n"
            "    instance.withRouting(health='/up')\n"
            "    def configure():\n"
            "        instance.withRouting(web='routes/web.py')\n"
            "    configure()\n"
            "    return instance.create()\n",
        )
        with self.assertRaisesRegex(BootstrapEditError, "Helper configure"):
            editor.routing("api", self.base / "routes/api.py")

    def testHelperGlobalNameDoesNotCaptureAFactoryLocal(self) -> None:
        """
        Keep module helper globals separate from equally named factory locals.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def configure():\n"
            "    app.withRouting(web='routes/web.py')\n"
            "def build():\n"
            "    app = Application()\n"
            "    app.withRouting(health='/up')\n"
            "    configure()\n"
            "    return app.create()\n",
        )
        self.assertValid(editor.routing("api", self.base / "routes/api.py"))

    def testConditionalApplicationRebindingIsRejected(self) -> None:
        """
        Refuse ambiguous reassignment before selecting a routing receiver.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        with self.assertRaises(BootstrapEditError):
            self.editor(
                "app = Application()\n"
                "app.withRouting(health='/up')\n"
                "if enabled:\n    app = other\n"
                "app.create()\n",
            )

    def testConditionalHelperParameterRebindCannotHideRouteMutation(
        self,
    ) -> None:
        """
        Reject routing that can still receive the original app after a branch.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def configure(application):\n"
            "    if enabled:\n        application = other\n"
            "    application.withRouting(web='routes/web.py')\n"
            "app = Application()\napp.withRouting(health='/up')\n"
            "configure(app)\napp.create()\n",
        )
        with self.assertRaisesRegex(BootstrapEditError, "Helper configure"):
            editor.routing("api", self.base / "routes/api.py")

    def testHelperLocalBindingIsSeparateFromApplicationClosure(self) -> None:
        """
        Avoid treating a helper-local name as the application's global.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def configure():\n"
            "    app = other\n"
            "    app.withRouting(web='routes/web.py')\n"
            "app = Application()\napp.withRouting(health='/up')\n"
            "configure()\napp.create()\n",
        )
        self.assertValid(editor.routing("api", self.base / "routes/api.py"))

    def testConditionalFactoryReturnsAreRejected(self) -> None:
        """
        Reject registration around conditional application factory returns.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor(
            "def build():\n"
            "    app = Application()\n"
            "    if early:\n"
            "        return app\n"
            "    return app.create()\n",
        )
        with self.assertRaises(BootstrapEditError):
            editor.lifespan(self.base / "bootstrap/lifespan.py")

    def testExternalOrInvalidLifespanImportPathsAreRejected(self) -> None:
        """
        Reject lifespan modules outside the root or with invalid import names.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("app = Application()\napp.create()\n")
        for path in (
            self.base.parent / "outside.py",
            self.base / "invalid-name/lifespan.py",
        ):
            with self.subTest(path=path), self.assertRaises(BootstrapEditError):
                editor.lifespan(path)

    def testGeneratedBootstrapExecutesInTheCorrectOrder(self) -> None:
        """
        Execute generated routing before application initialization.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.

        class Application:
            """Provide ``withRouting`` and ``create`` on the ``Application`` fixture."""

            def __init__(self) -> None:
                """
                Initialize the application test double event log.

                Returns
                -------
                None
                    Store an empty list of configuration events.
                """
                # Track the order in which the generated bootstrap runs.
                self.events = []

            def withRouting(self, **kwargs: object) -> Application:
                """
                Record a routing configuration event.

                Parameters
                ----------
                kwargs : object
                    Routing keyword arguments supplied by the bootstrap.

                Returns
                -------
                Application
                    Return this application instance for fluent calls.
                """
                # Record routing arguments before initialization.
                self.events.append(("routing", kwargs))
                return self

            def create(self) -> Application:
                """
                Record application initialization.

                Returns
                -------
                Application
                    Return this application instance for fluent calls.
                """
                # Record initialization after the routing setup.
                self.events.append(("created", None))
                return self

        editor = self.editor("app = Application().create()\n")
        result = editor.routing("api", self.base / "routes/api.py")
        namespace = {"Application": Application}
        exec(  # Verify generated application code.
            compile(result, str(self.path), "exec"),
            namespace,
        )
        self.assertEqual(
            namespace["app"].events,
            [("routing", {"api": "routes/api.py"}), ("created", None)],
        )

    def testModifiedCallsHaveUniqueKeywordNames(self) -> None:
        """
        Keep keyword argument names unique after routing edits.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise the bootstrap edit and verify the expected source.
        editor = self.editor("app = Application()\napp.withRouting(health='/up')\n")
        result = editor.routing("api", self.base / "routes/api.py")
        calls = [
            n
            for n in ast.walk(ast.parse(result))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        ]
        for call in calls:
            names = [kw.arg for kw in call.keywords]
            self.assertEqual(len(names), len(set(names)))
