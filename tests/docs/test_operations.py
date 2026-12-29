# ruff: noqa: PT009
# Keep the same native unittest checks as the isolated reader tests.
"""
Exercise exact operation lookup in source and staged distributions.

Check public imports, declarations, execution modes and stale records.
"""

import ast
import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from orionis.guidelines.catalog import build_catalog, declarations, exports, source
from orionis.guidelines.operations import operation
from orionis.metadata import VERSION
from tests.docs.test_agent_guidelines import read_guide

_PACKAGE = Path(__file__).resolve().parents[2] / "orionis"


class TestOperations(unittest.TestCase):
    """
    Validate typed facades and the contextual lookup examples.

    Keep all builds isolated from the checked-out package.
    """

    def testDeclarationsCoverEveryTypedExport(self) -> None:
        """
        Count every public overload independently of the index generator.

        Returns
        -------
        None
            Require both languages to preserve every declared source line.
        """
        facades = _PACKAGE / "support" / "facades"
        owners = exports(_PACKAGE)
        self.assertEqual(
            set(owners.values()),
            {p.relative_to(_PACKAGE).as_posix() for p in facades.glob("*.pyi")},
        )
        for owner, path in owners.items():
            tree = ast.parse(source(_PACKAGE, path))
            cls = next(
                n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == owner
            )
            actual = declarations(source(_PACKAGE, path), owner)
            expected = [
                (node.name, node.lineno)
                for node in cls.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name not in {"getFacadeAccessor", "resolve"}
                and not node.name.startswith("_")
            ]
            self.assertCountEqual(
                expected,
                [
                    (name, int(line.split()[0]))
                    for name, lines in actual.items()
                    for line in lines
                ],
            )
            for name, signatures in actual.items():
                for lang in ("en", "es"):
                    with self.subTest(owner=owner, member=name, lang=lang):
                        card = operation(_PACKAGE, f"{owner}.{name}", lang)
                        self.assertIn(
                            f"from orionis.support.facades import {owner}",
                            card,
                        )
                        for line in signatures:
                            number, _, signature = line.partition(" ")
                            self.assertIn(f"{path}:{number}  {signature}", card)
                        self.assertTrue((_PACKAGE / card.splitlines()[-1]).is_file())

    def testDispatchContractsMatchImplementations(self) -> None:
        """
        Compare typed operations with their full runtime definitions.

        Returns
        -------
        None
            Preserve parameter kinds, defaults, overloads and return modes.
        """
        cases = (
            ("Route", "get", "http/routes/router.py", "Router"),
            ("Queue", "dispatch", "queues/manager.py", "QueueManager"),
            ("Inertia", "render", "inertia/inertia.py", "Inertia"),
            ("Mail", "send", "mail/pending.py", "PendingMail"),
            ("Application", "withRouting", "foundation/application.py", "Application"),
        )
        for owner, method, path, cls in cases:
            card = operation(
                _PACKAGE,
                f"orionis.support.facades.{owner}.{method}",
                "en",
            )
            self.assertNotIn("Conflicting signatures", card)
            definitions = declarations(source(_PACKAGE, path), cls)[method]
            if owner == "Mail":
                definitions = definitions[:-1]
            for line in definitions:
                signature = line.partition(" ")[2]
                if owner == "Application":
                    signature = signature.replace(
                        " -> Self",
                        " -> Awaitable[IApplication]",
                    )
                self.assertIn(signature, card)
            self.assertEqual(card.count(".pyi:"), len(definitions))

    def testReaderDistinguishesScopesAndAwaitBehavior(self) -> None:
        """
        Read localized examples in a process without an application.

        Returns
        -------
        None
            Distinguish direct, deferred, streaming and request-scoped calls.
        """
        for symbol, fragments in (
            ("Route.get", ("RouterProvider", "FluentRoute", "síncrona")),
            ("Queue.dispatch", ("PendingDispatch", "await pending", "QueueProvider")),
            (
                "Application.withRouting",
                (
                    "-> Self",
                    "Awaitable[IApplication]",
                    "*, websocket:",
                    "docs:",
                    "inertia:",
                ),
            ),
            (
                "Schema.validate",
                (
                    "from orionis.schemas.validator import Schema as Validator",
                    "validate[S:",
                    "await Validator.validate",
                ),
            ),
            ("McpTestClient.stream", ("async for", "AsyncIterator[")),
            ("Inertia.render", ("petición activa", "await Inertia.render")),
            ("Mail.send", ("mailable:", "view:", "content:")),
        ):
            result = read_guide("--operation", symbol, "--lang", "es")
            self.assertEqual(result.returncode, 0, result.stderr)
            text = result.stdout.decode()
            self.assertIn(f"Orionis {VERSION}", text)
            for fragment in fragments:
                self.assertIn(fragment, text)

    def testReaderRejectsUnsupportedSelections(self) -> None:
        """
        Avoid inference from feedback, homonyms or contract-only methods.

        Returns
        -------
        None
            Reject invalid modes and distinguish absence from a dynamic API.
        """
        for term in (
            "Route.inventedOperation",
            "route.get",
            "Test.setDiscoveryRoot",
            "Http.preload",
            "orionis.schemas.Schema.validate",
            "orionis.support.facades.Schema.validate",
        ):
            self.assertIn("No exact declaration", operation(_PACKAGE, term, "en"))
        for args in (
            ("../Queue.dispatch",),
            ("Queue._private",),
            ("Queue.dispatch", "--lines", "1:2"),
            ("Queue.dispatch", "--find", "x"),
            ("Queue.dispatch", "--module", "queues"),
            ("Queue.dispatch", "CORE.md"),
        ):
            result = read_guide("--operation", *args)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(b"Traceback", result.stderr)

    def testPackagedDataRejectsDrift(self) -> None:
        """
        Rebuild an index and reject stale declarations or conflicting examples.

        Returns
        -------
        None
            Exercise deterministic generation, fallback and conflict handling.
        """
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for path in (
                "support/facades/__init__.py",
                "support/facades/queue.pyi",
                "queues/contracts/manager.py",
            ):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(_PACKAGE / path, root / path)
            (record,) = build_catalog(root, VERSION)
            baseline = record.read_bytes()
            self.assertEqual(json.loads(baseline)["version"], VERSION)
            build_catalog(root, VERSION)
            self.assertEqual(record.read_bytes(), baseline)
            expected = operation(_PACKAGE, "Queue.dispatch", "en")
            self.assertEqual(operation(root, "Queue.dispatch", "en"), expected)
            for broken in (b"{}", b"invalid", b'{"format": -1}'):
                record.write_bytes(broken)
                self.assertIn("Stale index", operation(root, "Queue.dispatch", "en"))
            record.write_bytes(baseline)
            stub = root / "support/facades/queue.pyi"
            changed = stub.read_text(encoding="utf-8").replace("timeout:", "deadline:")
            stub.write_text(changed, encoding="utf-8")
            result = operation(root, "Queue.dispatch", "en")
            self.assertIn("Stale index", result)
            self.assertIn("deadline:", result)
            self.assertIn("Conflicting signatures", result)
            self.assertNotIn("await pending", result)
