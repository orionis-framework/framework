# ruff: noqa: ANN001, F821, PT009, PT027, UP037
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep a quoted unresolved type name to exercise conservative metadata.

"""Exercise dependency resolution across Python signatures."""

from orionis.introspection.dependencies.entities.signature import (
    Signature,
)
from orionis.introspection.dependencies.reflection import (
    ReflectDependencies,
)
from orionis.test import TestCase

# ---------------------------------------------------------------------------
# Target fixtures used across multiple test classes
# ---------------------------------------------------------------------------


class _NoArgs:
    """Declare a constructor without explicit arguments."""

    def __init__(self) -> None:
        """Initialize the test helper.

        Returns
        -------
        None
            No return value.
        """


class _AllResolved:
    """Declare typed constructor dependencies."""

    def __init__(self, dep: _AllResolved) -> None:
        """Initialize the test helper.

        Parameters
        ----------
        dep : _AllResolved
            Constructor dependency with a fully resolved signature.

        Returns
        -------
        None
            No return value.
        """
        self.dep = dep


class _WithDefault:
    """Declare a constructor dependency with a default."""

    def __init__(self, value: int = 10) -> None:
        """Initialize the test helper.

        Parameters
        ----------
        value : int
            Integer with a default visible to the signature inspector.

        Returns
        -------
        None
            No return value.
        """
        self.value = value


class _WithBuiltin:
    """Annotate a constructor parameter with a built-in type."""

    def __init__(self, name: str) -> None:
        """Initialize the test helper.

        Parameters
        ----------
        name : str
            Required string argument for constructor reflection.

        Returns
        -------
        None
            No return value.
        """
        self.name = name


class _Unannotated:
    """Declare a constructor parameter without an annotation."""

    def __init__(self, x) -> None:
        """Initialize the test helper.

        Parameters
        ----------
        x : object
            Unannotated argument used to test unresolved dependencies.

        Returns
        -------
        None
            No return value.
        """
        self.x = x


class _Mixed:
    """Combine annotated parameters and defaults in one constructor."""

    def __init__(
        self,
        dep: _Mixed,
        name: str,
        count: int = 0,
    ) -> None:
        """Initialize the test helper.

        Parameters
        ----------
        dep : _Mixed
            Service with a mix of resolvable and explicit inputs.
        name : str
            Required name supplied by the caller.
        count : int
            Optional integer with a declared default.

        Returns
        -------
        None
            No return value.
        """
        self.dep = dep
        self.name = name
        self.count = count

    def process(self, value: int, mode: str = "fast") -> str:
        """
        Return a string combining value and mode.

        Parameters
        ----------
        value : int
            Numeric value to process.
        mode : str, optional
            Processing mode, by default 'fast'.

        Returns
        -------
        str
            Formatted result string.
        """
        return f"{value}-{mode}"


class _KeywordOnly:
    """Declare keyword-only constructor parameters."""

    def __init__(self, *, label: str, count: int = 0) -> None:
        """Initialize the test helper.

        Parameters
        ----------
        label : str
            Required keyword-only label.
        count : int
            Optional keyword-only count.

        Returns
        -------
        None
            No return value.
        """
        self.label = label
        self.count = count


class _ForwardRef:
    """Refer to a constructor dependency by its string annotation."""

    def __init__(
        self,
        dep: "UnknownDependency",  # type: ignore[name-defined]
    ) -> None:
        """Initialize the test helper.

        Parameters
        ----------
        dep : 'UnknownDependency'
            Dependency referenced by an unresolved forward annotation.

        Returns
        -------
        None
            No return value.
        """
        self.dep = dep


def _plain_function(a: int, b: str = "hello") -> str:
    """
    Return a concatenation of a and b.

    Parameters
    ----------
    a : int
        Integer operand.
    b : str, optional
        String operand, by default 'hello'.

    Returns
    -------
    str
        String combining both arguments.
    """
    return f"{a}-{b}"


async def _async_function(x: int) -> int:
    """
    Return x unchanged (async fixture).

    Parameters
    ----------
    x : int
        Input value.

    Returns
    -------
    int
        Same value as x.
    """
    return x


# ---------------------------------------------------------------------------
# ReflectDependencies — constructor
# ---------------------------------------------------------------------------


class TestReflectDependenciesInit(TestCase):
    """Verify construction of a dependency reflector."""

    def testInitWithNoneTarget(self) -> None:
        """
        Assert that ReflectDependencies accepts None as a valid target.

        Returns
        -------
        None
            No return value.
        """
        rd = ReflectDependencies(None)
        self.assertIsInstance(rd, ReflectDependencies)

    def testInitWithClassTarget(self) -> None:
        """
        Assert that ReflectDependencies accepts a class as its target.

        Returns
        -------
        None
            No return value.
        """
        rd = ReflectDependencies(_Mixed)
        self.assertIsInstance(rd, ReflectDependencies)

    def testInitWithCallableTarget(self) -> None:
        """
        Assert that ReflectDependencies accepts a plain function as target.

        Returns
        -------
        None
            No return value.
        """
        rd = ReflectDependencies(_plain_function)
        self.assertIsInstance(rd, ReflectDependencies)

    def testInitWithNoArgs(self) -> None:
        """
        Assert that ReflectDependencies can be instantiated without arguments.

        Returns
        -------
        None
            No return value.
        """
        rd = ReflectDependencies()
        self.assertIsInstance(rd, ReflectDependencies)


# ---------------------------------------------------------------------------
# constructorSignature
# ---------------------------------------------------------------------------


class TestConstructorSignatureNoArgs(TestCase):
    """Verify the empty dependency set of a no-argument constructor."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _NoArgs.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_NoArgs)

    def testReturnsSignature(self) -> None:
        """
        Assert that constructorSignature returns a Signature instance.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(self.rd.constructorSignature(), Signature)

    def testOrderedIsEmpty(self) -> None:
        """
        Assert that ordered is empty when constructor has no parameters.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertEqual(sig.ordered, {})

    def testNoArgumentsRequiredIsTrue(self) -> None:
        """
        Assert that noArgumentsRequired returns True for a no-arg constructor.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertTrue(sig.noArgumentsRequired())

    def testHasUnresolvedArgumentsIsFalse(self) -> None:
        """
        Assert that hasUnresolvedArguments is False for a no-arg constructor.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertFalse(sig.hasUnresolvedArguments())


class TestConstructorSignatureWithDefault(TestCase):
    """Verify handling of constructor parameter defaults."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _WithDefault.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_WithDefault)

    def testValueIsInResolved(self) -> None:
        """
        Assert that the 'value' parameter appears in resolved dependencies.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertIn("value", sig.resolved)

    def testValueIsInOrdered(self) -> None:
        """
        Assert that the 'value' parameter appears in ordered dependencies.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertIn("value", sig.ordered)

    def testValueIsNotInUnresolved(self) -> None:
        """
        Assert that the 'value' parameter is absent from unresolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertNotIn("value", sig.unresolved)

    def testArgumentHasCorrectDefault(self) -> None:
        """
        Assert that the Argument for 'value' stores 10 as its default.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertEqual(sig.resolved["value"].default, 10)

    def testArgumentIsResolvedTrue(self) -> None:
        """
        Assert that the Argument for 'value' has resolved set to True.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertTrue(sig.resolved["value"].resolved)


class TestConstructorSignatureWithBuiltin(TestCase):
    """Verify handling of built-in constructor parameter types."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _WithBuiltin.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_WithBuiltin)

    def testNameIsInUnresolved(self) -> None:
        """
        Assert that a builtin-typed parameter ends up in unresolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertIn("name", sig.unresolved)

    def testNameIsNotInResolved(self) -> None:
        """
        Assert that a builtin-typed parameter is absent from resolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertNotIn("name", sig.resolved)

    def testArgumentIsResolvedFalse(self) -> None:
        """
        Assert that the Argument for 'name' has resolved set to False.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertFalse(sig.unresolved["name"].resolved)

    def testArgumentClassNameIsStr(self) -> None:
        """
        Assert that the Argument for 'name' records 'str' as class_name.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertEqual(sig.unresolved["name"].class_name, "str")


class TestConstructorSignatureUnannotated(TestCase):
    """Verify handling of unannotated constructor parameters."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _Unannotated.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_Unannotated)

    def testXIsInUnresolved(self) -> None:
        """
        Assert that an unannotated parameter appears in unresolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertIn("x", sig.unresolved)

    def testXIsNotInResolved(self) -> None:
        """
        Assert that an unannotated parameter is absent from resolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertNotIn("x", sig.resolved)

    def testArgumentResolvedIsFalse(self) -> None:
        """
        Assert that the Argument for 'x' has resolved set to False.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertFalse(sig.unresolved["x"].resolved)


class TestConstructorSignatureMixed(TestCase):
    """Verify signatures with both explicit and default dependencies."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _Mixed.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_Mixed)

    def testDepIsInResolved(self) -> None:
        """
        Assert that the non-builtin annotated 'dep' param is in resolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertIn("dep", sig.resolved)

    def testNameIsInUnresolved(self) -> None:
        """
        Assert that the builtin-typed 'name' param is in unresolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertIn("name", sig.unresolved)

    def testCountIsInResolved(self) -> None:
        """
        Assert that the default-valued 'count' param is in resolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertIn("count", sig.resolved)

    def testOrderedHasThreeKeys(self) -> None:
        """
        Assert that ordered contains exactly three entries for _Mixed.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertEqual(len(sig.ordered), 3)


# ---------------------------------------------------------------------------
# methodSignature
# ---------------------------------------------------------------------------


class TestMethodSignature(TestCase):
    """Verify dependency extraction from method signatures."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _Mixed.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_Mixed)

    def testReturnsSignature(self) -> None:
        """
        Assert that methodSignature returns a Signature instance.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(self.rd.methodSignature("process"), Signature)

    def testValueIsInUnresolved(self) -> None:
        """
        Assert that 'value' (builtin int) appears in unresolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.methodSignature("process")
        self.assertIn("value", sig.unresolved)

    def testModeIsInResolved(self) -> None:
        """
        Assert that 'mode' (default-valued) appears in resolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.methodSignature("process")
        self.assertIn("mode", sig.resolved)

    def testOrderedHasTwoKeys(self) -> None:
        """
        Assert that ordered contains exactly two entries for process().

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.methodSignature("process")
        self.assertEqual(len(sig.ordered), 2)

    def testModeDefaultIsFast(self) -> None:
        """
        Assert that the Argument for 'mode' stores 'fast' as its default.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.methodSignature("process")
        self.assertEqual(sig.resolved["mode"].default, "fast")

    def testMissingMethodRaisesAttributeError(self) -> None:
        """
        Assert that requesting a non-existent method raises AttributeError.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(AttributeError):
            self.rd.methodSignature("non_existent_method_xyz")


# ---------------------------------------------------------------------------
# callableSignature
# ---------------------------------------------------------------------------


class TestCallableSignaturePlainFunction(TestCase):
    """Verify dependency extraction from ordinary functions."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _plain_function.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_plain_function)

    def testReturnsSignature(self) -> None:
        """
        Assert that callableSignature returns a Signature instance.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(self.rd.callableSignature(), Signature)

    def testAIsInUnresolved(self) -> None:
        """
        Assert that 'a' (builtin int, no default) appears in unresolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.callableSignature()
        self.assertIn("a", sig.unresolved)

    def testBIsInResolved(self) -> None:
        """
        Assert that 'b' (default value) appears in resolved.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.callableSignature()
        self.assertIn("b", sig.resolved)

    def testOrderedHasTwoKeys(self) -> None:
        """
        Assert that ordered contains exactly two entries.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.callableSignature()
        self.assertEqual(len(sig.ordered), 2)

    def testBDefaultIsHello(self) -> None:
        """
        Assert that the Argument for 'b' stores 'hello' as its default.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.callableSignature()
        self.assertEqual(sig.resolved["b"].default, "hello")


class TestCallableSignatureAsyncFunction(TestCase):
    """Verify dependency extraction from asynchronous functions."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _async_function.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_async_function)

    def testReturnsSignature(self) -> None:
        """
        Assert that callableSignature on an async function returns Signature.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(self.rd.callableSignature(), Signature)

    def testXIsInUnresolved(self) -> None:
        """
        Assert that 'x' (builtin int) appears in unresolved for async fn.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.callableSignature()
        self.assertIn("x", sig.unresolved)


class TestCallableSignatureNonCallable(TestCase):
    """Verify rejection of noncallable signature targets."""

    def testNonCallableRaisesTypeError(self) -> None:
        """
        Assert that calling callableSignature on a non-callable raises TypeError.

        Returns
        -------
        None
            No return value.
        """
        # A plain integer is not callable; signature inspection must fail
        rd = ReflectDependencies(42)
        with self.assertRaises(TypeError):
            rd.callableSignature()

    def testUninspectableCallableRaisesValueError(self) -> None:
        """
        Assert that builtins without a signature surface a ValueError.

        Returns
        -------
        None
            No return value.

        Notes
        -----
        ``inspect.signature(min)`` raises because the builtin exposes no
        text signature.
        """
        rd = ReflectDependencies(min)
        with self.assertRaises(ValueError):
            rd.callableSignature()


# ---------------------------------------------------------------------------
# Forward-referenced (string) annotations
# ---------------------------------------------------------------------------


class TestForwardReferencedAnnotations(TestCase):
    """Verify resolution of forward-referenced annotations."""

    def setUp(self) -> None:
        """
        Instantiate a ReflectDependencies over the forward-reference fixture.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_ForwardRef)

    def testForwardReferenceIsResolvedAsString(self) -> None:
        """
        Assert that string annotations fall back to the typing module.

        Returns
        -------
        None
            No return value.
        """
        argument = self.rd.constructorSignature().ordered["dep"]
        self.assertEqual(argument.module_name, "typing")
        self.assertEqual(argument.class_name, "UnknownDependency")
        self.assertIs(argument.type, str)

    def testForwardReferenceIsMarkedResolvedButNotSchema(self) -> None:
        """
        Assert that forward references never qualify as msgspec schemas.

        Returns
        -------
        None
            No return value.
        """
        argument = self.rd.constructorSignature().ordered["dep"]
        self.assertTrue(argument.resolved)
        self.assertFalse(argument.is_schema)


# ---------------------------------------------------------------------------
# Keyword-only parameters
# ---------------------------------------------------------------------------


class TestKeywordOnlyParameters(TestCase):
    """Verify preservation of keyword-only parameters."""

    def setUp(self) -> None:
        """
        Prepare a ReflectDependencies instance wrapping _KeywordOnly.

        Returns
        -------
        None
            No return value.
        """
        self.rd = ReflectDependencies(_KeywordOnly)

    def testLabelIsKeywordOnly(self) -> None:
        """
        Assert that 'label' is marked is_keyword_only in the Argument.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertTrue(sig.unresolved["label"].is_keyword_only)

    def testCountIsKeywordOnly(self) -> None:
        """
        Assert that 'count' (with default) is marked is_keyword_only.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertTrue(sig.resolved["count"].is_keyword_only)

    def testGetKeywordOnlyContainsLabel(self) -> None:
        """
        Assert that getKeywordOnly returns 'label' from the signature.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertIn("label", sig.getKeywordOnly())

    def testGetPositionalOnlyIsEmpty(self) -> None:
        """
        Assert that getPositionalOnly is empty for an all-keyword-only class.

        Returns
        -------
        None
            No return value.
        """
        sig = self.rd.constructorSignature()
        self.assertEqual(sig.getPositionalOnly(), {})
