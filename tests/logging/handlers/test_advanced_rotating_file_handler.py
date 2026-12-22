# ruff: noqa: PLR0913, PT009, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep the fixture factory aligned with the handler constructor options.
"""Exercise ``orionis.logging.handlers.advanced_rotating_file_handler``."""

import gzip
import logging
import os
from contextlib import redirect_stderr
from datetime import datetime, timedelta
from io import StringIO
from logging import LogRecord
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from orionis.logging.contracts.suffix_resolver import SuffixResolver
from orionis.logging.handlers.advanced_rotating_file_handler import (
    AdvancedRotatingFileHandler,
)
from orionis.test import TestCase

# Template shared by every handler built in this module.
_PATH_TEMPLATE = "logs/app_{suffix}.log"

# Directory, relative to the application root, holding the produced files.
_LOG_DIR = "logs"

# Number of distinct suffixes required to overflow the internal path cache.
_CACHE_OVERFLOW = 52


class _FixedSuffixResolver(SuffixResolver):
    """Provide a rotation strategy returning a suffix controlled by the test."""

    __slots__ = ("suffix",)

    def __init__(self, suffix: str = "fixed") -> None:
        """Store the suffix reported to the handler.

        Parameters
        ----------
        suffix : str
            File suffix returned to the rotating handler.

        Returns
        -------
        None
            No return value.
        """
        self.suffix = suffix

    def getSuffix(self, _dt: object = None) -> str:
        """Return the suffix currently configured.

        Parameters
        ----------
        _dt : object
            Timestamp supplied to the fixed suffix resolver.

        Returns
        -------
        str
            The current suffix used to name rotated log files.
        """
        return self.suffix

    def getNextRotationTime(self, current_time: datetime) -> datetime:
        """Return the moment one hour after the supplied one.

        Parameters
        ----------
        current_time : datetime
            Reference time from which to calculate the next rotation.

        Returns
        -------
        datetime
            The next rotation instant, exactly one hour after the supplied time.
        """
        return current_time + timedelta(hours=1)


class _ExplodingStream:
    """Stream double failing on every write attempt."""

    __slots__ = ("attempts", "closed")

    def __init__(self) -> None:
        """Prepare the counters inspected by the assertions.

        Returns
        -------
        None
            No return value.
        """
        self.attempts: int = 0
        self.closed: bool = False

    def write(self, _line: str) -> int:
        """Fail instead of writing the supplied line.

        Parameters
        ----------
        _line : str
            Log line rejected by the failing stream.

        Returns
        -------
        int
            Byte count unavailable after the simulated stream failure.

        Raises
        ------
        OSError
            Raised by this helper to exercise the failure path.
        """
        self.attempts += 1
        error_msg = "the stream is not writable"
        raise OSError(error_msg)

    def close(self) -> None:
        """Mark the stream as closed.

        Returns
        -------
        None
            No return value.
        """
        self.closed = True


class _ExplodingPattern:
    """Provide a pattern double failing on every file name inspection."""

    __slots__ = ()

    def match(self, _name: str) -> None:
        """Fail instead of matching the supplied file name.

        Parameters
        ----------
        _name : str
            Rotated file name presented to the matcher.

        Returns
        -------
        None
            Raise ``OSError`` instead of returning a value.

        Raises
        ------
        OSError
            Raised by this helper to exercise the failure path.
        """
        error_msg = "the file name cannot be inspected"
        raise OSError(error_msg)


def _make_handler(
    root: str,
    *,
    resolver: SuffixResolver | None = None,
    path_template: str = _PATH_TEMPLATE,
    max_bytes: int | None = None,
    backup_count: int = 5,
    delay: bool = True,
    compress_rotated: bool = False,
) -> AdvancedRotatingFileHandler:
    """Return a rotating handler anchored to the given application root.

    Parameters
    ----------
    root : str
        Temporary application root for log files.
    resolver : SuffixResolver | None
        Strategy that calculates the rotated file suffix.
    path_template : str
        Path template used to locate active and rotated files.
    max_bytes : int | None
        Optional file size threshold for rotation.
    backup_count : int
        Number of rotated logs to retain.
    delay : bool
        Whether to defer opening the log until the first write.
    compress_rotated : bool
        Whether to compress logs after rotation.

    Returns
    -------
    AdvancedRotatingFileHandler
        A rotating file handler rooted at the supplied application directory.
    """
    return AdvancedRotatingFileHandler(
        path_template=path_template,
        suffix_resolver=resolver or _FixedSuffixResolver(),
        max_bytes=max_bytes,
        backup_count=backup_count,
        delay=delay,
        compress_rotated=compress_rotated,
        app_root=root,
    )


def _make_record(message: str = "log record") -> LogRecord:
    """Return a minimal informational record.

    Parameters
    ----------
    message : str
        Text stored on the informational log entry.

    Returns
    -------
    LogRecord
        An INFO record carrying the supplied message without exception details.
    """
    return LogRecord(
        name="tests.logging",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=(),
        exc_info=None,
    )


def _seed_file(directory: Path, name: str, mtime: float) -> Path:
    """Create a file with a deterministic modification time.

    Parameters
    ----------
    directory : Path
        Directory that receives the seeded log file.
    name : str
        Name of the file to create.
    mtime : float
        Modification time expressed as a Unix timestamp.

    Returns
    -------
    Path
        The seeded file's path after setting its modification time.
    """
    path = directory / name
    path.write_text("seeded content", encoding="utf-8")
    os.utime(path, (mtime, mtime))
    return path


class TestAdvancedRotatingFileHandlerInitialisation(TestCase):
    """Test advanced rotating file handler initialisation."""

    def setUp(self) -> None:
        """Create a temporary application root and the handler registry.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmp = TemporaryDirectory()
        self.enterContext(self._tmp)

    def testDelayedHandlerKeepsTheStreamClosed(self) -> None:
        """Postpone opening the file until the first record.

        Validates that configuring a channel never creates an empty log file.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name)
        self.addCleanup(handler.close)
        self.assertIsNone(handler.stream)

    def testEagerHandlerOpensTheStreamImmediately(self) -> None:
        """Open the file as soon as the handler is built.

        Validates the eager mode used when logging must never be delayed.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name, delay=False)
        self.addCleanup(handler.close)
        self.assertIsNotNone(handler.stream)

    def testConstructorStoresTheRotationSettings(self) -> None:
        """Keep every rotation setting supplied to the constructor.

        Validates that the factory options survive untouched in the handler.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(
            self._tmp.name,
            path_template="logs/custom_{suffix}.log",
            max_bytes=1024,
            backup_count=10,
            compress_rotated=True,
        )
        self.addCleanup(handler.close)
        self.assertEqual(handler.path_template, "logs/custom_{suffix}.log")
        self.assertEqual(handler.max_bytes, 1024)
        self.assertEqual(handler.backup_count, 10)
        self.assertTrue(handler.compress_rotated)

    def testConstructorAnchorsTheApplicationRoot(self) -> None:
        """Convert the application root into a path object.

        Validates that relative templates are always resolved from the project
        directory.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name)
        self.addCleanup(handler.close)
        self.assertEqual(handler.app_root, Path(self._tmp.name))

    def testConstructorCompilesTheCleanupPattern(self) -> None:
        """Compile the pattern matching the files owned by the channel.

        Validates that only the files produced by this template are eligible
        for removal.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name)
        self.addCleanup(handler.close)
        self.assertTrue(handler._cleanup_pattern.match("app_2025-04-09.log"))
        self.assertIsNone(handler._cleanup_pattern.match("other.log"))


class TestAdvancedRotatingFileHandlerPathResolution(TestCase):
    """Test advanced rotating file handler path resolution."""

    def setUp(self) -> None:
        """Create a temporary application root and a delayed handler.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmp = TemporaryDirectory()
        self.enterContext(self._tmp)
        self._handler = _make_handler(self._tmp.name)
        self.addCleanup(self._handler.close)

    def testResolvedPathReplacesThePlaceholder(self) -> None:
        """Replace the suffix placeholder of the configured template.

        Validates the file name produced for a given rotation window.

        Returns
        -------
        None
            No return value.
        """
        resolved = self._handler._resolvePath("2025-04-09_14")
        self.assertEqual(Path(resolved).name, "app_2025-04-09_14.log")

    def testResolvedPathIsAnchoredToTheApplicationRoot(self) -> None:
        """Resolve the template against the application root.

        Validates that relative templates never depend on the working
        directory.

        Returns
        -------
        None
            No return value.
        """
        resolved = Path(self._handler._resolvePath("anchored"))
        self.assertEqual(resolved.parent, Path(self._tmp.name) / _LOG_DIR)

    def testResolvedPathCreatesTheParentDirectory(self) -> None:
        """Create the directory tree required by the resolved path.

        Validates that a missing folder never prevents the file from opening.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(
            self._tmp.name,
            path_template="deep/nested/logs/app_{suffix}.log",
        )
        try:
            handler._resolvePath("nested")
            expected = Path(self._tmp.name) / "deep" / "nested" / "logs"
            self.assertTrue(expected.is_dir())
        finally:
            handler.close()

    def testResolvedPathIsCachedPerSuffix(self) -> None:
        """Reuse the cached path when the suffix has not changed.

        Validates the cache that keeps the hot logging path free of filesystem
        work.

        Returns
        -------
        None
            No return value.
        """
        first = self._handler._resolvePath("cached")
        second = self._handler._resolvePath("cached")
        self.assertIs(first, second)

    def testDifferentSuffixesResolveToDifferentPaths(self) -> None:
        """Produce one path per rotation window.

        Validates that the cache never mixes two different suffixes.

        Returns
        -------
        None
            No return value.
        """
        self.assertNotEqual(
            self._handler._resolvePath("2025-04-09_14"),
            self._handler._resolvePath("2025-04-09_15"),
        )

    def testPathCacheIsClearedWhenItGrowsTooMuch(self) -> None:
        """Discard the cached paths once the cache grows beyond its limit.

        Validates the guard protecting size based rotation, which produces a
        unique suffix on every chunk.

        Returns
        -------
        None
            No return value.
        """
        for index in range(_CACHE_OVERFLOW):
            self._handler._resolvePath(f"suffix-{index}")
        self.assertEqual(len(self._handler._path_cache), 1)


class TestAdvancedRotatingFileHandlerRotationDecision(TestCase):
    """Test advanced rotating file handler rotation decision."""

    def setUp(self) -> None:
        """Create a temporary application root and the handler registry.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmp = TemporaryDirectory()
        self.enterContext(self._tmp)

    def testRotationIsRequiredWhenTheSuffixChanges(self) -> None:
        """Rotate as soon as the rotation window changes.

        Validates the time based rotation trigger.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name)
        self.addCleanup(handler.close)
        handler.current_suffix = "1970-01-01"
        self.assertTrue(handler._shouldRotate("2025-04-09"))

    def testRotationIsRequiredWhenTheSizeReachesTheThreshold(self) -> None:
        """Rotate as soon as the file reaches the configured size.

        Validates the size based rotation trigger.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name, max_bytes=100)
        self.addCleanup(handler.close)
        handler.current_suffix = "stable"
        handler.file_size = 100
        self.assertTrue(handler._shouldRotate("stable"))

    def testRotationIsSkippedBelowTheThreshold(self) -> None:
        """Keep writing while the file stays below the configured size.

        Validates the steady state of a size based channel.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name, max_bytes=100)
        self.addCleanup(handler.close)
        handler.current_suffix = "stable"
        handler.file_size = 99
        self.assertFalse(handler._shouldRotate("stable"))

    def testRotationIsSkippedWithoutASizeThreshold(self) -> None:
        """Keep writing when no size threshold is configured.

        Validates the steady state of a purely time based channel.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name)
        self.addCleanup(handler.close)
        handler.current_suffix = "stable"
        handler.file_size = 10_000
        self.assertFalse(handler._shouldRotate("stable"))


class TestAdvancedRotatingFileHandlerEmit(TestCase):
    """Test advanced rotating file handler emit."""

    def setUp(self) -> None:
        """Create a temporary application root and a delayed handler.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmp = TemporaryDirectory()
        self.enterContext(self._tmp)
        self._resolver = _FixedSuffixResolver("emit")
        self._handler = _make_handler(self._tmp.name, resolver=self._resolver)
        self.addCleanup(self._handler.close)

    def _readLog(self) -> str:
        """Return the content of the file currently written by the handler.

        Returns
        -------
        str
            The UTF-8 contents of the active application log.
        """
        return Path(self._tmp.name, _LOG_DIR, "app_emit.log").read_text(
            encoding="utf-8",
        )

    def testEmitWritesTheFormattedRecord(self) -> None:
        """Write the formatted message followed by a line break.

        Validates the payload handed over to the underlying stream.

        Returns
        -------
        None
            No return value.
        """
        self._handler.emit(_make_record("first message"))
        self.assertEqual(self._readLog(), "first message\n")

    def testEmitAppendsEveryRecord(self) -> None:
        """Append each record to the file already opened.

        Validates that the stream is reused instead of truncating the file.

        Returns
        -------
        None
            No return value.
        """
        self._handler.emit(_make_record("first message"))
        self._handler.emit(_make_record("second message"))
        self.assertEqual(self._readLog(), "first message\nsecond message\n")

    def testEmitTracksTheWrittenSize(self) -> None:
        """Account for every written byte, including the line break.

        Validates the counter driving size based rotation.

        Returns
        -------
        None
            No return value.
        """
        self._handler.emit(_make_record("12345"))
        self.assertEqual(self._handler.file_size, 6)

    def testEmitTracksUtf8BytesForRotation(self) -> None:
        """Count encoded bytes when deciding whether to rotate a log file.

        Returns
        -------
        None
            No return value.
        """
        self._handler.emit(_make_record("café"))
        path = Path(self._tmp.name, _LOG_DIR, "app_emit.log")
        self.assertEqual(self._handler.file_size, path.stat().st_size)
        self.assertEqual(self._handler.file_size, len("café\n".encode()))

    def testEmitReportsWriteFailuresThroughTheHandlerHook(self) -> None:
        """Report a failing stream through the standard error hook.

        Exercise the default logging error hook with diagnostics enabled.

        Returns
        -------
        None
            No return value.
        """
        stream = _ExplodingStream()
        self._handler.current_suffix = self._resolver.suffix
        self._handler.current_path = str(
            Path(self._tmp.name, _LOG_DIR, "app_emit.log"),
        )
        self._handler.stream = stream  # type: ignore[assignment]
        buffer = StringIO()
        with (
            patch.object(logging, "raiseExceptions", new=True),
            redirect_stderr(buffer),
        ):
            self._handler.emit(_make_record("never written"))
        self.assertEqual(stream.attempts, 1)
        self.assertIn("--- Logging error ---", buffer.getvalue())


class TestAdvancedRotatingFileHandlerRotation(TestCase):
    """Test advanced rotating file handler rotation."""

    def setUp(self) -> None:
        """Create a temporary application root and the handler registry.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmp = TemporaryDirectory()
        self.enterContext(self._tmp)

    def testSuffixChangeOpensANewFile(self) -> None:
        """Write to a new file once the rotation window changes.

        Validates that records never leak into the closed window.

        Returns
        -------
        None
            No return value.
        """
        resolver = _FixedSuffixResolver("first")
        handler = _make_handler(self._tmp.name, resolver=resolver)
        self.addCleanup(handler.close)
        handler.emit(_make_record("first window"))
        resolver.suffix = "second"
        handler.emit(_make_record("second window"))
        produced = sorted(
            path.name for path in Path(self._tmp.name, _LOG_DIR).glob("*.log")
        )
        self.assertEqual(produced, ["app_first.log", "app_second.log"])

    def testRotationCompressesTheClosedFile(self) -> None:
        """Archive the closed file when compression is enabled.

        Validates the size based channel policy of compressing every chunk.

        Returns
        -------
        None
            No return value.
        """
        resolver = _FixedSuffixResolver("first")
        handler = _make_handler(
            self._tmp.name,
            resolver=resolver,
            compress_rotated=True,
        )
        self.addCleanup(handler.close)
        handler.emit(_make_record("first window"))
        resolver.suffix = "second"
        handler.emit(_make_record("second window"))
        archive = Path(self._tmp.name, _LOG_DIR, "app_first.log.gz")
        self.assertTrue(archive.exists())
        self.assertFalse(Path(self._tmp.name, _LOG_DIR, "app_first.log").exists())

    def testRotationResetsTheHandlerState(self) -> None:
        """Forget the current file once the rotation completes.

        Validates that the next record reopens a stream from scratch.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name)
        self.addCleanup(handler.close)
        handler.emit(_make_record())
        handler._rotateFile()
        self.assertIsNone(handler.stream)
        self.assertIsNone(handler.current_path)
        self.assertIsNone(handler.current_suffix)
        self.assertEqual(handler.file_size, 0)

    def testRotationWithoutAnOpenStreamDoesNotRaise(self) -> None:
        """Rotate an idle handler without raising.

        Validates the guard protecting a rotation requested before the first
        record.

        Returns
        -------
        None
            No return value.
        """
        handler = _make_handler(self._tmp.name)
        self.addCleanup(handler.close)
        handler._rotateFile()
        self.assertIsNone(handler.current_path)

    def testReopeningAWindowKeepsTheExistingSize(self) -> None:
        """Restore the size of a file written by a previous run.

        Validates that an existing file is appended to instead of being
        measured as empty, which would postpone size based rotation.

        Returns
        -------
        None
            No return value.
        """
        resolver = _FixedSuffixResolver("resumed")
        first = _make_handler(self._tmp.name, resolver=resolver)
        self.addCleanup(first.close)
        first.emit(_make_record("12345"))
        first.close()
        written = Path(self._tmp.name, _LOG_DIR, "app_resumed.log").stat().st_size
        second = _make_handler(self._tmp.name, resolver=resolver)
        self.addCleanup(second.close)
        second.emit(_make_record("67890"))
        self.assertEqual(second.file_size, written + len("67890\n"))


class TestAdvancedRotatingFileHandlerCompression(TestCase):
    """Test advanced rotating file handler compression."""

    def setUp(self) -> None:
        """Create a temporary application root and a compressing handler.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmp = TemporaryDirectory()
        self.enterContext(self._tmp)
        self._handler = _make_handler(self._tmp.name, compress_rotated=True)
        self.addCleanup(self._handler.close)

    def testCompressionRemovesTheOriginalFile(self) -> None:
        """Remove the original file once it has been archived.

        Validates that compression never duplicates the stored data.

        Returns
        -------
        None
            No return value.
        """
        source = Path(self._tmp.name) / "rotated.log"
        source.write_text("archived content", encoding="utf-8")
        self._handler._compressFile(str(source))
        self.assertFalse(source.exists())

    def testArchiveContainsTheOriginalBytes(self) -> None:
        """Preserve the original content inside the archive.

        Validates that the produced file is a readable gzip stream.

        Returns
        -------
        None
            No return value.
        """
        source = Path(self._tmp.name) / "rotated.log"
        source.write_bytes(b"verifiable gzip content")
        self._handler._compressFile(str(source))
        with gzip.open(Path(self._tmp.name, "rotated.log.gz"), "rb") as archive:
            self.assertEqual(archive.read(), b"verifiable gzip content")

    def testMissingSourceIsIgnored(self) -> None:
        """Ignore a compression request for a missing file.

        Validates that a failed rotation never interrupts logging.

        Returns
        -------
        None
            No return value.
        """
        missing = Path(self._tmp.name) / "ghost.log"
        self._handler._compressFile(str(missing))
        self.assertFalse(Path(self._tmp.name, "ghost.log.gz").exists())

    def testFailedCompressionPreservesAnExistingArchive(self) -> None:
        """Preserve an existing archive when its replacement cannot be read.

        An archive predating this operation does not belong to failed-work cleanup.

        Returns
        -------
        None
            No return value.
        """
        unreadable = Path(self._tmp.name) / "rotated.log"
        unreadable.mkdir()
        archive = Path(self._tmp.name) / "rotated.log.gz"
        archive.write_text("stale archive", encoding="utf-8")
        self._handler._compressFile(str(unreadable))
        self.assertEqual(archive.read_text(encoding="utf-8"), "stale archive")
        self.assertTrue(unreadable.is_dir())


class TestAdvancedRotatingFileHandlerCleanup(TestCase):
    """Test advanced rotating file handler cleanup."""

    def setUp(self) -> None:
        """Create a temporary application root and the log directory.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmp = TemporaryDirectory()
        self.enterContext(self._tmp)
        self._logs = Path(self._tmp.name) / _LOG_DIR
        self._logs.mkdir(parents=True, exist_ok=True)

    def _makeHandler(self, backup_count: int) -> AdvancedRotatingFileHandler:
        """Return a tracked handler keeping the given number of files.

        Parameters
        ----------
        backup_count : int
            Number of historical log files to keep.

        Returns
        -------
        AdvancedRotatingFileHandler
            A handler with the requested retention count and automatic test cleanup.
        """
        handler = _make_handler(self._tmp.name, backup_count=backup_count)
        self.addCleanup(handler.close)
        return handler

    def testCleanupIsSkippedWithoutAnActiveFile(self) -> None:
        """Skip the cleanup while no file has been opened.

        Validates that an idle handler never inspects the log directory.

        Returns
        -------
        None
            No return value.
        """
        stale = _seed_file(self._logs, "app_stale.log", 1000)
        self._makeHandler(1)._cleanupOldFiles()
        self.assertTrue(stale.exists())

    def testCleanupRemovesTheFilesBeyondTheBackupCount(self) -> None:
        """Keep only the newest files allowed by the backup count.

        Validates the retention policy applied after every rotation.

        Returns
        -------
        None
            No return value.
        """
        newest = _seed_file(self._logs, "app_3.log", 3000)
        middle = _seed_file(self._logs, "app_2.log", 2000)
        oldest = _seed_file(self._logs, "app_1.log", 1000)
        handler = self._makeHandler(2)
        handler.current_path = str(newest)
        handler._cleanupOldFiles()
        self.assertTrue(newest.exists())
        self.assertTrue(middle.exists())
        self.assertFalse(oldest.exists())

    def testCleanupRemovesTheArchiveOfADiscardedFile(self) -> None:
        """Remove the archive belonging to a discarded log file.

        Validates that compressed rotations are subject to the same retention
        policy, and that a file removed twice is silently ignored.

        Returns
        -------
        None
            No return value.
        """
        newest = _seed_file(self._logs, "app_keep.log", 3000)
        discarded = _seed_file(self._logs, "app_drop.log", 2000)
        archive = _seed_file(self._logs, "app_drop.log.gz", 1000)
        handler = self._makeHandler(1)
        handler.current_path = str(newest)
        handler._cleanupOldFiles()
        self.assertTrue(newest.exists())
        self.assertFalse(discarded.exists())
        self.assertFalse(archive.exists())

    def testCleanupIgnoresFilesOwnedByAnotherChannel(self) -> None:
        """Preserve the files produced by another channel.

        Validates that the compiled pattern scopes the retention policy to the
        files of this template.

        Returns
        -------
        None
            No return value.
        """
        newest = _seed_file(self._logs, "app_1.log", 2000)
        foreign = _seed_file(self._logs, "other.log", 1000)
        handler = self._makeHandler(1)
        handler.current_path = str(newest)
        handler._cleanupOldFiles()
        self.assertTrue(foreign.exists())

    def testCleanupDoesNotTreatTemplatePunctuationAsRegex(self) -> None:
        """
        Keep files whose names only match regex interpretations of a template.

        Returns
        -------
        None
            Assert that cleanup treats template punctuation literally.
        """
        newest = _seed_file(self._logs, "app_1.log", 2000)
        foreign = _seed_file(self._logs, "app_0xlog", 1000)
        handler = self._makeHandler(1)
        handler.current_path = str(newest)

        handler._cleanupOldFiles()

        self.assertTrue(foreign.exists())

    def testCleanupNeverPropagatesFilesystemErrors(self) -> None:
        """Swallow any error raised while inspecting the log directory.

        Validates that a failing cleanup never breaks the logging pipeline.

        Returns
        -------
        None
            No return value.
        """
        stale = _seed_file(self._logs, "app_1.log", 1000)
        handler = self._makeHandler(1)
        handler.current_path = str(stale)
        handler._cleanup_pattern = _ExplodingPattern()  # type: ignore[assignment]
        handler._cleanupOldFiles()
        self.assertTrue(stale.exists())


class TestAdvancedRotatingFileHandlerClose(TestCase):
    """Test advanced rotating file handler close."""

    def setUp(self) -> None:
        """Create a temporary application root and a delayed handler.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._tmp = TemporaryDirectory()
        self.enterContext(self._tmp)
        self._handler = _make_handler(self._tmp.name)
        self.addCleanup(self._handler.close)

    def testCloseReleasesTheStream(self) -> None:
        """Release the file descriptor held by the handler.

        Validates that a closed handler never keeps the log file locked.

        Returns
        -------
        None
            No return value.
        """
        self._handler.emit(_make_record())
        self._handler.close()
        self.assertIsNone(self._handler.stream)

    def testCloseWithoutAnOpenStreamDoesNotRaise(self) -> None:
        """Close an idle handler without raising.

        Validates the guard protecting a handler that never emitted a record.

        Returns
        -------
        None
            No return value.
        """
        self._handler.close()
        self.assertIsNone(self._handler.stream)

    def testCloseIsIdempotent(self) -> None:
        """Allow repeated close calls without raising.

        Validates that shutting down an already closed handler is a no-op.

        Returns
        -------
        None
            No return value.
        """
        self._handler.emit(_make_record())
        self._handler.close()
        self._handler.close()
        self.assertIsNone(self._handler.stream)
