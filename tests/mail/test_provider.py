# ruff: noqa: PT009, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.mail.provider``."""

import ast
import inspect
from pathlib import Path
from textwrap import dedent
from typing import get_overloads
from orionis.container.context.scope import ScopedContext
from orionis.container.providers.deferrable_provider import DeferrableProvider
from orionis.foundation.application import Application
from orionis.foundation.core_providers import CORE_PROVIDERS
from orionis.mail.composer import MailComposer
from orionis.mail.contracts.manager import IMailManager
from orionis.mail.entities.address import Address
from orionis.mail.entities.attachment import Attachment
from orionis.mail.manager import MailManager
from orionis.mail.pending import PendingMail
from orionis.mail.provider import MailProvider
from orionis.support import facades as facades_package
from orionis.support.facades.mail import Mail
from orionis.test import TestCase

# The facade specializes these operations for its registered service.
_FACADE_METHODS = frozenset({"getFacadeAccessor", "resolve"})


class AlertService:
    """Consume the manager through constructor injection."""

    __slots__ = ("mail",)

    def __init__(self, mail: IMailManager) -> None:
        """Initialize ``mail``.

        Parameters
        ----------
        mail : IMailManager
            Mail manager exposed to the provider.

        Returns
        -------
        None
            Initialize ``mail`` on the instance.
        """
        self.mail = mail


def stub_methods() -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    """
    Parse the facade stub and return its declared methods.

    Returns
    -------
    list[ast.FunctionDef | ast.AsyncFunctionDef]
        Declarations found inside the stubbed facade class.
    """
    root = Path(__file__).resolve().parents[2]
    source = (root / "orionis/support/facades/mail.pyi").read_text(encoding="utf-8")
    facade = next(
        node for node in ast.parse(source).body if isinstance(node, ast.ClassDef)
    )
    return [
        node
        for node in facade.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]


class TestMailProvider(TestCase):
    """Test ``MailProvider``."""

    def testIsAnEagerCoreProvider(self) -> None:
        """Ship as an eager core provider instead of a deferred one.

        Validates that the facade is pinned during normal startup.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertIn(MailProvider, CORE_PROVIDERS)
        self.assertFalse(issubclass(MailProvider, DeferrableProvider))
        self.assertTrue(inspect.iscoroutinefunction(MailProvider.boot))

    def testRegistersTheComposerAndTheManagerContract(self) -> None:
        """Bind the shared composer and the manager contract as singletons.

        Validates the wiring used by dependency injection.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        recorded: list[tuple[object, object]] = []

        class RecordingApp:
            """Provide ``singleton`` on the ``RecordingApp`` fixture."""

            __slots__ = ()

            def singleton(self, abstract: object, concrete: object) -> None:
                """Record one binding without touching a real container.

                Parameters
                ----------
                abstract : object
                    Mail service contract used as the binding key.
                concrete : object
                    Implementation registered for the mail service.

                Returns
                -------
                None
                    Record the result in ``recorded``.
                """
                recorded.append((abstract, concrete))

        MailProvider(RecordingApp()).register()
        self.assertEqual(
            recorded,
            [(MailComposer, MailComposer), (IMailManager, MailManager)],
        )


class TestMailFacade(TestCase):
    """Test mail facade."""

    def setUp(self) -> None:
        """Keep test-time resolutions out of the ambient runner scope.

        Returns
        -------
        None
            Prepare ``scope_token`` for the test.
        """
        self.scope_token = ScopedContext.setCurrentScope(None)

    def tearDown(self) -> None:
        """Restore the runner scope after each resolution.

        Returns
        -------
        None
            Clean up the test fixture.
        """
        ScopedContext.reset(self.scope_token)

    async def testFacadeAndConstructorInjectionUseTheSameSingleton(self) -> None:
        """Resolve one manager for the facade and for injected consumers.

        Validates the wiring of the booted application.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        app = Application()
        manager = await app.make(IMailManager)
        service = await app.build(AlertService)

        self.assertIsInstance(manager, MailManager)
        self.assertIs(service.mail, manager)
        self.assertIs(await Mail.resolve(), manager)
        self.assertIs(Mail._pinned_instance, manager)

    def testIsExportedByTheFacadesPackage(self) -> None:
        """Expose the facade from the shared facades package.

        Validates that consumers can import it like every other facade.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertIn("Mail", facades_package.__all__)
        self.assertIs(facades_package.Mail, Mail)

    def testEveryFacadeEntryImmediatelyReturnsPendingMail(self) -> None:
        """Return a usable chain without an intermediate await.

        Validates that no deferred dispatcher reaches application code.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        calls = (
            Mail.mailer("file"),
            Mail.fromAddress(Address("from@example.com")),
            Mail.to("to@example.com"),
            Mail.cc("cc@example.com"),
            Mail.bcc("bcc@example.com"),
            Mail.replyTo("reply@example.com"),
            Mail.subject("Notice"),
            Mail.attach(Attachment.fromStorage("guide.pdf")),
        )
        for pending in calls:
            self.assertIsInstance(pending, PendingMail)
            self.assertFalse(inspect.isawaitable(pending))

    def testRuntimeFacadeOnlyDeclaresItsAccessor(self) -> None:
        """Keep the runtime facade free of method stubs.

        Validates that the metaclass dispatch is never shadowed.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertIs(Mail.getFacadeAccessor(), IMailManager)
        own_methods = {
            name
            for name, value in vars(Mail).items()
            if isinstance(value, (staticmethod, classmethod))
        }
        self.assertEqual(own_methods, {"getFacadeAccessor"})


class TestMailFacadeStub(TestCase):
    """Test mail facade stub."""

    def testDeclaresTheManagerContractAndFacadeMethods(self) -> None:
        """Publish every mail manager entry and the typed service accessors.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        declared = {method.name for method in stub_methods()}
        self.assertEqual(declared, IMailManager.__abstractmethods__ | _FACADE_METHODS)

    def testDeclaresEveryEntryAsAClassMethod(self) -> None:
        """Declare each entry with the facade class as its receiver.

        Validates that class-level calls type check for consumers.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for method in stub_methods():
            with self.subTest(method=method.name):
                decorators = {ast.unparse(node) for node in method.decorator_list}
                expected = {"classmethod"}
                if method.name == "send":
                    expected.add("overload")
                self.assertEqual(decorators, expected)
                positional = method.args.posonlyargs or method.args.args
                self.assertEqual(positional[0].arg, "cls")

    def testResolutionAndDeliveryAreDeclaredAsynchronous(self) -> None:
        """Declare service resolution and message delivery as coroutines.

        Validates that composition stays synchronous for consumers.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for method in stub_methods():
            self.assertEqual(
                isinstance(method, ast.AsyncFunctionDef),
                method.name in {"resolve", "send", "raw", "html"},
                msg=method.name,
            )

    def testSendDeclaresItsThreeOverloads(self) -> None:
        """Publish the Mailable, view, and Content overloads of send.

        Validates the typed surface used by application code.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        sends = [method for method in stub_methods() if method.name == "send"]
        self.assertEqual(len(sends), 3)
        self.assertEqual(
            [[arg.arg for arg in method.args.posonlyargs] for method in sends],
            [["cls", "mailable"], ["cls", "view"], ["cls", "content"]],
        )

    def testSignaturesMatchTheImplementation(self) -> None:
        """Keep stub parameters, defaults, and returns aligned with the manager.

        Validates that autocompletion never advertises a wrong signature.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        methods = stub_methods()
        for name in sorted({method.name for method in methods}):
            target = getattr(Mail if name in _FACADE_METHODS else MailManager, name)
            declarations = [method for method in methods if method.name == name]
            implementations = get_overloads(target) or [target]
            for stub, function in zip(declarations, implementations, strict=True):
                with self.subTest(method=name, signature=ast.unparse(stub.args)):
                    runtime = ast.parse(dedent(inspect.getsource(function))).body[0]
                    if not isinstance(runtime, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        self.fail(f"{name} must refer to a method")
                    if runtime.returns is None or stub.returns is None:
                        self.fail(f"{name} must declare a return annotation")
                    # Instance methods on the manager are called on the facade class.
                    receiver = (runtime.args.posonlyargs or runtime.args.args)[0]
                    receiver.arg = "cls"
                    self.assertEqual(ast.unparse(stub.args), ast.unparse(runtime.args))
                    expected_return = (
                        Mail.getFacadeAccessor().__name__
                        if name == "resolve"
                        else ast.unparse(runtime.returns)
                    )
                    self.assertEqual(ast.unparse(stub.returns), expected_return)
