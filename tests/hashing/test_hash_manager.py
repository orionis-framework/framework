# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.hashing.hash_manager``."""

import asyncio
from dataclasses import asdict
from orionis.foundation.config.hashing.entities.hashing import Hashing
from orionis.hashing.contracts.hash_manager import IHashManager
from orionis.hashing.contracts.hasher import IHasher
from orionis.hashing.exceptions import HashDriverNotSupportedException
from orionis.hashing.hash_manager import HashManager
from orionis.hashing.hashers.argon2_hasher import Argon2Hasher
from orionis.hashing.hashers.bcrypt_hasher import BcryptHasher
from orionis.test import TestCase

# Cheap cost parameters shared by every test in this module. Argon2
# requires memory_cost >= 8 * parallelism, so 32 KiB leaves room for the
# tests raising the parallelism to two lanes.
_ARGON2_OPTIONS: dict[str, int] = {"memory": 32, "threads": 1, "time": 1}
_BCRYPT_OPTIONS: dict[str, int] = {"rounds": 4}


class _StubApp:
    """Provide an application double returning a fixed hashing configuration."""

    __slots__ = ("requested", "section")

    def __init__(self, section: object) -> None:
        """Store the configuration section handed to the manager.

        Parameters
        ----------
        section : object
            Value returned for the ``hashing`` configuration key.

        Returns
        -------
        None
            No return value.
        """
        self.section = section
        self.requested: list[str] = []

    def config(self, key: str) -> object:
        """
        Return the stored configuration section.

        Parameters
        ----------
        key : str
            Configuration key requested by the manager.

        Returns
        -------
        object
            The stored section, whatever key is requested.
        """
        self.requested.append(key)
        return self.section


def build_config(driver: str = "argon2") -> Hashing:
    """
    Build a hashing configuration entity with cheap cost parameters.

    Parameters
    ----------
    driver : str
        Default driver written into the configuration.

    Returns
    -------
    Hashing
        Configuration entity ready to be handed to the manager.
    """
    return Hashing(
        driver=driver,
        argon2=dict(_ARGON2_OPTIONS),
        bcrypt=dict(_BCRYPT_OPTIONS),
    )


def build_manager(driver: str = "argon2", *, as_entity: bool = False) -> HashManager:
    """
    Build a manager backed by the application double.

    Parameters
    ----------
    driver : str
        Default driver used by the manager.
    as_entity : bool
        Whether the application exposes the configuration as a typed
        entity instead of a plain dictionary.

    Returns
    -------
    HashManager
        Manager configured with cheap cost parameters.
    """
    config = build_config(driver)
    section = config if as_entity else asdict(config)
    return HashManager(_StubApp(section))  # type: ignore[arg-type]


class TestHashManagerLayout(TestCase):
    """Test hash manager layout."""

    def testImplementsTheManagerContract(self) -> None:
        """Register the manager as an implementation of its contract.

        Validates the binding resolved through the Hash facade.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(build_manager(), IHashManager)

    def testDoesNotExposeAnInstanceDictionary(self) -> None:
        """Keep instances free of an attribute dictionary.

        Validates that the empty slots of the contracts propagate to the
        manager.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(hasattr(build_manager(), "__dict__"))


class TestHashManagerConstruction(TestCase):
    """Test hash manager construction."""

    def testReadsOnlyTheHashingSection(self) -> None:
        """Read the hashing section from the application configuration.

        Validates that the manager never reaches for unrelated keys.

        Returns
        -------
        None
            No return value.
        """
        app = _StubApp(asdict(build_config()))
        HashManager(app)  # type: ignore[arg-type]
        self.assertEqual(app.requested, ["hashing"])

    def testAcceptsAConfigurationDictionary(self) -> None:
        """Accept a plain dictionary and convert it into an entity.

        Validates the branch taken when the configuration comes from the
        compiled application state.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        self.assertEqual(manager.getDefaultDriver(), "argon2")
        self.assertIsInstance(manager.driver(), Argon2Hasher)

    def testAcceptsAnAlreadyBuiltConfigurationEntity(self) -> None:
        """Accept a typed entity without rebuilding it.

        Validates the branch taken when the application exposes the
        configuration as an entity.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager(as_entity=True)
        self.assertEqual(manager.getDefaultDriver(), "argon2")
        self.assertIsInstance(manager.driver(), Argon2Hasher)

    def testUsesTheConfiguredDriverAsDefault(self) -> None:
        """Promote the configured driver to the default one.

        Validates that the application chooses the algorithm without
        touching any call site.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager("bcrypt")
        self.assertEqual(manager.getDefaultDriver(), "bcrypt")
        self.assertIsInstance(manager.driver(), BcryptHasher)

    def testMissingSectionFallsBackToTheEntityDefaults(self) -> None:
        """Fall back to the entity defaults when the section is absent.

        Validates the guard covering an application whose configuration
        does not declare a hashing section, since `config()` resolves an
        unknown key to None.

        Returns
        -------
        None
            No return value.
        """
        expected = str(Hashing().driver)
        for section in (None, {}):
            manager = HashManager(_StubApp(section))  # type: ignore[arg-type]
            self.assertEqual(manager.getDefaultDriver(), expected)
            self.assertIsInstance(manager.driver(), IHasher)


class TestHashManagerDriverResolution(TestCase):
    """Test hash manager driver resolution."""

    def testResolvesADriverByName(self) -> None:
        """Resolve a named driver regardless of the configured default.

        Validates the escape hatch used to verify legacy hashes.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(build_manager().driver("bcrypt"), BcryptHasher)

    def testFallsBackToTheDefaultForAnEmptyName(self) -> None:
        """Treat an empty name as a request for the default driver.

        Validates the guard covering an unset configuration value.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        self.assertIs(manager.driver(""), manager.driver())

    def testCachesEveryResolvedDriver(self) -> None:
        """Return the same instance for repeated resolutions.

        Validates that drivers are built once and reused afterwards.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        self.assertIs(manager.driver(), manager.driver("argon2"))

    def testKeepsOneInstancePerDriverName(self) -> None:
        """Keep a separate instance for every requested driver.

        Validates that the cache is keyed by driver name.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        self.assertIsNot(manager.driver("argon2"), manager.driver("bcrypt"))

    def testUnsupportedDriverErrorListsTheSupportedOnes(self) -> None:
        """Report the rejected name and the supported alternatives.

        Validates that the failure is actionable without a traceback.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(HashDriverNotSupportedException) as captured:
            build_manager().driver("md5")
        message = str(captured.exception)
        self.assertIn("md5", message)
        self.assertIn("argon2", message)
        self.assertIn("bcrypt", message)

    async def testAppliesTheConfiguredArgon2Costs(self) -> None:
        """Hand the configured Argon2id costs to the driver.

        Validates that the configuration reaches the produced hash.

        Returns
        -------
        None
            No return value.
        """
        hashed = await build_manager().make("secret")
        self.assertIn("m=32", hashed)
        self.assertIn("t=1", hashed)
        self.assertIn("p=1", hashed)

    async def testAppliesTheConfiguredBcryptRounds(self) -> None:
        """Hand the configured bcrypt cost factor to the driver.

        Validates that the configuration reaches the produced hash.

        Returns
        -------
        None
            No return value.
        """
        hashed = await build_manager("bcrypt").make("secret")
        self.assertTrue(hashed.startswith("$2b$04$"))


class TestHashManagerDelegation(TestCase):
    """Test hash manager delegation."""

    async def testMakeUsesTheDefaultDriver(self) -> None:
        """Produce hashes with the configured default driver.

        Validates that application code never picks an algorithm.

        Returns
        -------
        None
            No return value.
        """
        hashed = await build_manager().make("secret")
        self.assertTrue(hashed.startswith("$argon2id$"))

    async def testMakeAndCheckRoundTrip(self) -> None:
        """Verify a value against the hash the manager produced.

        Validates the round trip application code depends on.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        hashed = await manager.make("my-secret-password")
        self.assertTrue(await manager.check("my-secret-password", hashed))

    async def testCheckRejectsAnotherValue(self) -> None:
        """Reject a value that does not match the stored hash.

        Validates that verification is delegated without weakening it.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        hashed = await manager.make("my-secret-password")
        self.assertFalse(await manager.check("wrong-password", hashed))

    async def testMakeForwardsTheRoundsOverride(self) -> None:
        """Forward the per-call cost override to the active driver.

        Validates the tuning hook exposed by the shared contract.

        Returns
        -------
        None
            No return value.
        """
        self.assertIn("t=2", await build_manager().make("secret", rounds=2))

    async def testMakeForwardsTheMemoryOverride(self) -> None:
        """Forward the per-call memory override to the active driver.

        Validates the tuning hook exposed by the shared contract.

        Returns
        -------
        None
            No return value.
        """
        self.assertIn("m=16", await build_manager().make("secret", memory=16))

    async def testMakeForwardsTheThreadsOverride(self) -> None:
        """Forward the per-call parallelism override to the active driver.

        Validates the tuning hook exposed by the shared contract.

        Returns
        -------
        None
            No return value.
        """
        self.assertIn("p=2", await build_manager().make("secret", threads=2))

    def testGetAlgorithmReportsTheDefaultDriver(self) -> None:
        """Report the algorithm of the configured default driver.

        Validates the identifier surfaced to application code.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(build_manager().getAlgorithm(), "argon2id")
        self.assertEqual(build_manager("bcrypt").getAlgorithm(), "bcrypt")

    async def testNeedsRehashFollowsTheConfiguration(self) -> None:
        """Report a freshly produced hash as up to date.

        Validates that no needless rehash is triggered on login.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        self.assertFalse(manager.needsRehash(await manager.make("secret")))

    async def testNeedsRehashDetectsAForeignAlgorithm(self) -> None:
        """Report a hash from another driver as outdated.

        Validates the migration path between the shipped drivers.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        legacy = await manager.driver("bcrypt").make("secret")
        self.assertTrue(manager.needsRehash(legacy))

    def testSetRoundsReturnsTheManager(self) -> None:
        """Return the manager itself from the fluent setter.

        Validates the chaining style advertised by the contract.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        self.assertIs(manager.setRounds(2), manager)

    async def testSetRoundsUpdatesTheDefaultDriver(self) -> None:
        """Apply the new cost to the default driver of the manager.

        Validates that the fluent configuration is delegated.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        manager.setRounds(2)
        self.assertIn("t=2", await manager.make("secret"))

    async def testSetRoundsMarksEarlierHashesForRehash(self) -> None:
        """Flag hashes produced before the change for regeneration.

        Validates that raising the cost never invalidates stored
        credentials.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()
        hashed = await manager.make("secret")
        manager.setRounds(2)
        self.assertTrue(manager.needsRehash(hashed))
        self.assertTrue(await manager.check("secret", hashed))


class TestHashManagerConcurrency(TestCase):
    """Test hash manager concurrency."""

    async def testConcurrentHashingProducesVerifiableHashes(self) -> None:
        """Hash from several tasks without corrupting the shared cache.

        Validates the concurrency contract declared by the manager: the
        driver cache is written on first resolution and every later
        operation only reads it.

        Returns
        -------
        None
            No return value.
        """
        manager = build_manager()

        async def round_trip(index: int) -> bool:
            """Verify hashing and password checks for one indexed value.

            Parameters
            ----------
            index : int
                Index distinguishing the input used by this hashing task.

            Returns
            -------
            bool
                True if the manager verifies the indexed value against its fresh hash.
            """
            value = f"secret-{index}"
            return await manager.check(value, await manager.make(value))

        results = await asyncio.gather(*[round_trip(index) for index in range(16)])

        self.assertEqual(list(results), [True] * 16)
