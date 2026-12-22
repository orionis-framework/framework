# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.hashing.hashers.bcrypt_hasher``."""

import threading
from typing import Self
from orionis.hashing.contracts.hasher import IHasher
from orionis.hashing.exceptions import HashConfigurationException
from orionis.hashing.hashers.bcrypt_hasher import (
    DEFAULT_ROUNDS,
    MAX_ROUNDS,
    MIN_ROUNDS,
    BcryptHasher,
)
from orionis.test import TestCase

# Cheapest cost factor accepted by bcrypt, keeps the suite fast.
_ROUNDS: int = 4

# Encoded hash produced by another algorithm, used as a foreign input.
_FOREIGN_HASH: str = "$argon2id$v=19$m=8,t=1,p=1$c2FsdHNhbHQ$ZGlnZXN0"


def cheap_hasher(rounds: int = _ROUNDS) -> BcryptHasher:
    """
    Build a bcrypt hasher with a cost factor fit for a test suite.

    Parameters
    ----------
    rounds : int
        Cost factor applied by the driver.

    Returns
    -------
    BcryptHasher
        Hasher configured for fast execution.
    """
    return BcryptHasher(rounds=rounds)


class _ThreadRecordingHasher(BcryptHasher):
    """Record the thread that performs the blocking hashing work."""

    __slots__ = ("thread_ids",)

    def __init__(self: Self, *, rounds: int = _ROUNDS) -> None:
        """Start with an empty journal of worker threads.

        Parameters
        ----------
        rounds : int
            Default bcrypt cost for the instrumented hasher.

        Returns
        -------
        None
            No return value.
        """
        super().__init__(rounds=rounds)
        self.thread_ids: list[int] = []

    def _make(
        self: Self,
        value: str,
        *,
        rounds: int | None = None,
        memory: int | None = None,
        threads: int | None = None,
    ) -> str:
        """Record the executing thread before hashing.

        Parameters
        ----------
        value : str
            Plain text submitted to the bcrypt worker.
        rounds : int | None
            Optional bcrypt cost for this hash.
        memory : int | None
            Memory option forwarded through the common hasher interface.
        threads : int | None
            Thread count forwarded through the common hasher interface.

        Returns
        -------
        str
            The bcrypt hash produced on the recorded thread.
        """
        self.thread_ids.append(threading.get_ident())
        return super()._make(value, rounds=rounds, memory=memory, threads=threads)

    def _check(self: Self, value: str, hashed: str) -> bool:
        """Record the executing thread before verifying.

        Parameters
        ----------
        value : str
            Plain text submitted for verification.
        hashed : str
            Encoded hash against which to check the input.

        Returns
        -------
        bool
            True if the supplied value matches the bcrypt hash.
        """
        self.thread_ids.append(threading.get_ident())
        return super()._check(value, hashed)


class TestBcryptHasherLayout(TestCase):
    """Test bcrypt hasher layout."""

    def testImplementsTheHasherContract(self: Self) -> None:
        """Register the driver as an implementation of the hashing contract.

        Validates that the manager can resolve it as an IHasher.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(cheap_hasher(), IHasher)

    def testDoesNotExposeAnInstanceDictionary(self: Self) -> None:
        """Keep instances free of an attribute dictionary.

        Validates that the empty slots of the contract propagate to the
        driver.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(hasattr(cheap_hasher(), "__dict__"))

    def testReportsBcryptAsItsAlgorithm(self: Self) -> None:
        """Report bcrypt as the algorithm identifier of the driver.

        Validates the value exposed to callers inspecting the driver.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(cheap_hasher().getAlgorithm(), "bcrypt")


class TestBcryptHasherDefaults(TestCase):
    """Test bcrypt hasher defaults."""

    def testDeclaresTheBoundsImposedByTheAlgorithm(self: Self) -> None:
        """Declare the cost range supported by bcrypt itself.

        Validates the constants guarding the configuration.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(MIN_ROUNDS, 4)
        self.assertEqual(MAX_ROUNDS, 31)
        self.assertEqual(DEFAULT_ROUNDS, 12)

    def testAppliesTheDeclaredDefaultWhenNoCostIsGiven(self: Self) -> None:
        """Apply the declared default to a driver built without arguments.

        Validates the industry baseline used when the application does
        not override it.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(BcryptHasher()._rounds, DEFAULT_ROUNDS)


class TestBcryptHasherValidation(TestCase):
    """Test bcrypt hasher validation."""

    def testRejectsACostBelowTheMinimum(self: Self) -> None:
        """Reject a cost factor under the bcrypt lower bound.

        Validates the guard protecting the backend from an unsupported
        configuration.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(HashConfigurationException):
            BcryptHasher(rounds=MIN_ROUNDS - 1)

    def testRejectsACostAboveTheMaximum(self: Self) -> None:
        """Reject a cost factor over the bcrypt upper bound.

        Validates the guard protecting the application from an
        unaffordable configuration.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(HashConfigurationException):
            BcryptHasher(rounds=MAX_ROUNDS + 1)

    def testAcceptsBothEndsOfTheSupportedRange(self: Self) -> None:
        """Accept the two boundary values of the supported range.

        Validates that the guard is inclusive on both ends.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(BcryptHasher(rounds=MIN_ROUNDS)._rounds, MIN_ROUNDS)
        self.assertEqual(BcryptHasher(rounds=MAX_ROUNDS)._rounds, MAX_ROUNDS)

    def testRejectsNonIntegerCostFactors(self: Self) -> None:
        """Reject cost factors that are not integers.

        Validates that a textual or fractional value never reaches the
        backend.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(HashConfigurationException):
            BcryptHasher(rounds="12")  # type: ignore[arg-type]
        with self.assertRaises(HashConfigurationException):
            BcryptHasher(rounds=10.5)  # type: ignore[arg-type]

    def testRejectsBooleanCostFactors(self: Self) -> None:
        """Reject booleans even though they are integers in Python.

        Validates the explicit guard that keeps a flag from being read as
        a cost factor.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(HashConfigurationException):
            BcryptHasher(rounds=True)

    def testErrorMessageNamesTheSupportedRange(self: Self) -> None:
        """Report the supported range and the rejected value.

        Validates that the failure is actionable without a traceback.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(HashConfigurationException) as captured:
            BcryptHasher(rounds=99)
        message = str(captured.exception)
        self.assertIn(str(MIN_ROUNDS), message)
        self.assertIn(str(MAX_ROUNDS), message)
        self.assertIn("99", message)

    async def testRejectsAnInvalidOverrideAtCallTime(self: Self) -> None:
        """Reject an out of range override before hashing anything.

        Validates that a bad override fails loudly instead of silently
        falling back to the configured cost.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(HashConfigurationException):
            await cheap_hasher().make("secret", rounds=99)

    def testRejectsAnInvalidFluentValue(self: Self) -> None:
        """Reject an out of range value handed to the fluent setter.

        Validates that the configured state can never become unusable.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(HashConfigurationException):
            cheap_hasher().setRounds(MIN_ROUNDS - 1)


class TestBcryptHasherBackend(TestCase):
    """Test bcrypt hasher backend."""

    def testConstructionNeverTouchesTheBackend(self: Self) -> None:
        """Build the driver without importing its backend package.

        Validates that the driver stays constructible when the optional
        dependency is absent.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertIsNone(hasher._backend_class)
        self.assertIsNone(hasher._backend)

    def testImportsTheBackendClassOnlyOnce(self: Self) -> None:
        """Cache the backend class after the first import.

        Validates that repeated operations do not pay the import cost
        again.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertIs(hasher._backendClass(), hasher._backendClass())

    def testCachesTheDefaultBackendInstance(self: Self) -> None:
        """Reuse a single backend instance for the configured cost.

        Validates the caching that keeps hashing free of redundant
        allocations.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertIs(hasher._default(), hasher._default())

    async def testMakeReusesTheCachedBackend(self: Self) -> None:
        """Reuse the cached backend when no override is provided.

        Validates the fast path taken by the vast majority of calls.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        await hasher.make("secret")
        cached = hasher._backend
        await hasher.make("secret")
        self.assertIs(hasher._backend, cached)

    async def testOverridesNeverReplaceTheCachedBackend(self: Self) -> None:
        """Keep the cached backend untouched when a call overrides the cost.

        Validates that a per-call override stays scoped to that call.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        await hasher.make("secret")
        cached = hasher._backend
        await hasher.make("secret", rounds=5)
        self.assertIs(hasher._backend, cached)

    async def testForeignHashNeverReachesTheBackendInstance(self: Self) -> None:
        """Reject a foreign hash without building the backend instance.

        Validates the identify guard shared by check and needsRehash, which
        only needs the backend class to recognise the encoding.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertFalse(await hasher.check("secret", _FOREIGN_HASH))
        self.assertTrue(hasher.needsRehash(_FOREIGN_HASH))
        self.assertIsNone(hasher._backend)

    async def testHashingRunsOutsideTheEventLoopThread(self: Self) -> None:
        """Burn the hashing cost on a worker thread instead of the loop.

        Validates that a login never stalls the other requests served by
        the same worker.

        Returns
        -------
        None
            No return value.
        """
        hasher = _ThreadRecordingHasher()
        hashed = await hasher.make("secret")
        self.assertTrue(await hasher.check("secret", hashed))
        self.assertEqual(len(hasher.thread_ids), 2)
        self.assertNotIn(threading.get_ident(), hasher.thread_ids)


class TestBcryptHasherMake(TestCase):
    """Test bcrypt hasher make."""

    async def testProducesABcryptHash(self: Self) -> None:
        """Produce a hash carrying the bcrypt prefix and cost factor.

        Validates that the configured cost reaches the backend.

        Returns
        -------
        None
            No return value.
        """
        hashed = await cheap_hasher().make("secret")
        self.assertTrue(hashed.startswith("$2b$04$"))

    async def testNeverReturnsThePlainValue(self: Self) -> None:
        """Keep the plain value out of the produced hash.

        Validates the most basic guarantee expected from the driver.

        Returns
        -------
        None
            No return value.
        """
        self.assertNotIn("secret", await cheap_hasher().make("secret"))

    async def testIsSaltedPerCall(self: Self) -> None:
        """Produce a different hash for every call on the same value.

        Validates that a random salt is generated per call.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertNotEqual(await hasher.make("secret"), await hasher.make("secret"))

    async def testHonorsTheRoundsOverride(self: Self) -> None:
        """Apply the cost override to a single call.

        Validates the per-call tuning of the cost factor.

        Returns
        -------
        None
            No return value.
        """
        hashed = await cheap_hasher().make("secret", rounds=5)
        self.assertTrue(hashed.startswith("$2b$05$"))

    async def testIgnoresTheOptionsOfOtherAlgorithms(self: Self) -> None:
        """Ignore the memory and parallelism overrides.

        Validates that the shared contract stays usable even though
        bcrypt has no such parameters.

        Returns
        -------
        None
            No return value.
        """
        hashed = await cheap_hasher().make("secret", memory=1024, threads=8)
        self.assertTrue(hashed.startswith("$2b$04$"))


class TestBcryptHasherCheck(TestCase):
    """Test bcrypt hasher check."""

    async def testAcceptsTheOriginalValue(self: Self) -> None:
        """Accept the value the hash was produced from.

        Validates the round trip application code depends on.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertTrue(await hasher.check("secret", await hasher.make("secret")))

    async def testRejectsADifferentValue(self: Self) -> None:
        """Reject any value other than the hashed one.

        Validates that verification is not vulnerable to a partial match.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertFalse(await hasher.check("other", await hasher.make("secret")))

    async def testAcceptsAHashCreatedWithAnotherCost(self: Self) -> None:
        """Accept a hash produced with a different cost factor.

        Validates that raising the cost never locks existing users out.

        Returns
        -------
        None
            No return value.
        """
        legacy = await cheap_hasher().make("secret")
        self.assertTrue(await cheap_hasher(rounds=5).check("secret", legacy))

    async def testRejectsAMalformedHash(self: Self) -> None:
        """Reject an input that is not an encoded hash at all.

        Validates that unparsable data never raises through the driver.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(await cheap_hasher().check("secret", "not-a-hash"))

    async def testRejectsAnEmptyHash(self: Self) -> None:
        """Reject an empty hash without touching the backend.

        Validates the guard protecting the verification path from a
        missing stored value.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(await cheap_hasher().check("secret", ""))


class TestBcryptHasherNeedsRehash(TestCase):
    """Test bcrypt hasher needs rehash."""

    async def testFreshHashIsUpToDate(self: Self) -> None:
        """Report a hash created with the current cost as up to date.

        Validates that no needless rehash is triggered on login.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertFalse(hasher.needsRehash(await hasher.make("secret")))

    async def testOutdatedCostRequiresARehash(self: Self) -> None:
        """Report a hash created with a lower cost as outdated.

        Validates the upgrade path after raising the configured cost.

        Returns
        -------
        None
            No return value.
        """
        legacy = await cheap_hasher().make("secret")
        self.assertTrue(cheap_hasher(rounds=5).needsRehash(legacy))

    def testForeignAlgorithmRequiresARehash(self: Self) -> None:
        """Report a hash from another algorithm as outdated.

        Validates the migration path from another driver.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(cheap_hasher().needsRehash(_FOREIGN_HASH))

    def testMalformedHashRequiresARehash(self: Self) -> None:
        """Report an unparsable hash as outdated.

        Validates that corrupted data is regenerated instead of raising.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(cheap_hasher().needsRehash("not-a-hash"))

    def testEmptyHashRequiresARehash(self: Self) -> None:
        """Report an empty hash as outdated without touching the backend.

        Validates the guard covering a missing stored value.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(cheap_hasher().needsRehash(""))


class TestBcryptHasherConfiguration(TestCase):
    """Test bcrypt hasher configuration."""

    def testSetRoundsReturnsTheSameInstance(self: Self) -> None:
        """Return the driver itself from the fluent setter.

        Validates the chaining style advertised by the contract.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        self.assertIs(hasher.setRounds(5), hasher)

    async def testSetRoundsAppliesToLaterHashes(self: Self) -> None:
        """Apply the new cost factor to every subsequent hash.

        Validates that the cached backend is rebuilt after the change.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        hasher.setRounds(5)
        hashed = await hasher.make("secret")
        self.assertTrue(hashed.startswith("$2b$05$"))

    def testSetRoundsDropsTheCachedBackend(self: Self) -> None:
        """Drop the cached backend whenever the cost factor changes.

        Validates the invalidation that makes the new configuration
        effective.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        hasher._default()
        hasher.setRounds(5)
        self.assertIsNone(hasher._backend)

    async def testEarlierHashesRemainVerifiable(self: Self) -> None:
        """Keep verifying hashes produced before a configuration change.

        Validates that reconfiguring the driver never invalidates stored
        credentials.

        Returns
        -------
        None
            No return value.
        """
        hasher = cheap_hasher()
        hashed = await hasher.make("secret")
        hasher.setRounds(5)
        self.assertTrue(hasher.needsRehash(hashed))
        self.assertTrue(await hasher.check("secret", hashed))
