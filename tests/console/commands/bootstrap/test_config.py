# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.console.commands.bootstrap.config``."""

from __future__ import annotations
import hashlib
import json
import unittest
from asyncio import run
from http.client import IncompleteRead
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import patch
from urllib.error import URLError
from orionis.console.commands.bootstrap._config import (
    _RAW_ROOT,
    _TREE_URL,
    ConfigBootstrapper,
)
from orionis.console.commands.bootstrap.config import BootstrapConfigCommand
from orionis.foundation.core_config import CORE_CONFIG_SECTIONS

if TYPE_CHECKING:
    from urllib.request import Request


class _Response(BytesIO):
    """Provide the response interface consumed by urllib's context manager."""

    status = 200


def _file(path: str, content: bytes) -> dict[str, object]:
    """Construct GitHub's exact blob metadata for a fixture's byte content.

    Parameters
    ----------
    path : str
        Repository path advertised by the fixture.
    content : bytes
        Exact raw file contents to describe.

    Returns
    -------
    dict[str, object]
        Git blob metadata describing the supplied fixture bytes.
    """
    # Describe fixture bytes using the Git blob hashing format.
    return {
        "path": path,
        "type": "blob",
        "mode": "100644",
        "size": len(content),
        "sha": hashlib.sha1(
            f"blob {len(content)}\0".encode() + content,
            usedforsecurity=False,
        ).hexdigest(),
    }


def _tree(entries: list[dict[str, object]]) -> bytes:
    """Serialize a complete GitHub tree response.

    Parameters
    ----------
    entries : list[dict[str, object]]
        Repository entries to include in the complete manifest.

    Returns
    -------
    bytes
        Encoded JSON manifest with the supplied entries.
    """
    # Advertise a complete tree without making network requests.
    return json.dumps({"truncated": False, "tree": entries}).encode()


class TestConfigBootstrapper(unittest.TestCase):
    """Exercise master downloads, idempotence, errors, and destination security."""

    def setUp(self) -> None:
        """Create a disposable slim application and an isolated HTTP recorder.

        Returns
        -------
        None
            Initialize a disposable application and mocked HTTP responses.
        """
        # Isolate filesystem changes and intercept all GitHub requests.
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.app = SimpleNamespace(basePath=self.base, path=self._defaultPath)
        self.urls: list[str] = []
        self.responses: dict[str, bytes | Exception] = {}
        self.remote = patch(
            "orionis.console.commands.bootstrap._config.urlopen",
            side_effect=self._request,
        )
        self.remote.start()
        self.addCleanup(self.remote.stop)

    @staticmethod
    def _defaultPath(_key: str) -> None:
        """Keep the application double on its default configuration path.

        Parameters
        ----------
        _key : str
            Requested application path key.

        Returns
        -------
        None
            Defer path resolution to the framework's defaults.
        """
        # Represent an application with no loaded path overrides.
        return

    def _request(self, request: Request, *, timeout: int) -> _Response:
        """Respond only to registered fixtures while recording exact URLs.

        Parameters
        ----------
        request : Request
            Outgoing GitHub request supplied by the bootstrapper.
        timeout : int
            Configured connection and response timeout in seconds.

        Returns
        -------
        _Response
            In-memory response containing the registered fixture bytes.
        """
        # Serve only explicitly registered responses and record each URL.
        self.assertEqual(timeout, 30)
        self.urls.append(request.full_url)
        response = self.responses[request.full_url]
        if isinstance(response, Exception):
            raise response
        return _Response(response)

    def _fixtures(self, files: dict[str, bytes]) -> None:
        """Advertise fixtures and add their raw-content download responses.

        Parameters
        ----------
        files : dict[str, bytes]
            Repository paths mapped to their exact raw file contents.

        Returns
        -------
        None
            Register the manifest and raw-content responses for the fixtures.
        """
        # Use the same fixture bytes for metadata and response bodies.
        entries = [_file(path, content) for path, content in files.items()]
        self.responses[_TREE_URL] = _tree(entries)
        for path, content in files.items():
            self.responses[_RAW_ROOT + path] = content

    def testDownloadsOnlyConfigFromMasterAndPreservesByteContent(self) -> None:
        """Restore nested configuration and exclude unrelated files.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Include unrelated repository entries to verify subtree filtering.
        files = {
            "config/app.py": b"# Official\r\nAPP = 'orionis'\r\n",
            "config/cache/drivers.json": b'{"enabled":true}\n',
            "config/empty.txt": b"",
            "README.md": b"must not be downloaded",
            "app/controllers/example.py": b"must not be downloaded",
        }
        self._fixtures(files)
        manifest = json.loads(self.responses[_TREE_URL])
        manifest["tree"].append(
            {"path": "config/cache", "type": "tree", "mode": "040000"},
        )
        self.responses[_TREE_URL] = json.dumps(manifest).encode()

        result = ConfigBootstrapper(self.app).bootstrap()

        self.assertEqual(self.urls[0], _TREE_URL)
        self.assertTrue(all("/master/" in url for url in self.urls[1:]))
        self.assertEqual(len(self.urls), 4)
        self.assertIn(("CREATED", "config/cache"), result)
        for path, content in files.items():
            if path.startswith("config/"):
                self.assertEqual((self.base / path).read_bytes(), content)
            else:
                self.assertFalse((self.base / path).exists())
        self.assertEqual({path.name for path in self.base.iterdir()}, {"config"})

    def testPreservesExistingFilesAndSecondRunOnlyListsTree(self) -> None:
        """Keep developer changes and avoid redundant blob requests or writes.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Track content and timestamps across repeated recovery runs.
        self._fixtures(
            {"config/app.py": b"official", "config/database.py": b"database"},
        )
        config = self.base / "config"
        config.mkdir()
        existing = config / "app.py"
        existing.write_bytes(b"custom")
        original_mtime = existing.stat().st_mtime_ns

        first = ConfigBootstrapper(self.app).bootstrap()
        self.assertNotIn(_RAW_ROOT + "config/app.py", self.urls)
        self.assertIn(("EXISTS", "config/app.py"), first)
        created_mtime = (config / "database.py").stat().st_mtime_ns
        self.urls.clear()
        second = ConfigBootstrapper(self.app).bootstrap()

        self.assertEqual(self.urls, [_TREE_URL])
        self.assertTrue(all(status == "EXISTS" for status, _ in second))
        self.assertEqual(existing.read_bytes(), b"custom")
        self.assertEqual(existing.stat().st_mtime_ns, original_mtime)
        self.assertEqual((config / "database.py").stat().st_mtime_ns, created_mtime)

    def testSelectedFileDownloadsOnlyRequestedConfiguration(self) -> None:
        """Restore one requested module without downloading its siblings.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Include other modules and support files to detect broader recovery.
        self._fixtures(
            {
                "config/app.py": b"selected\r\n",
                "config/auth.py": b"unselected",
                "config/__init__.py": b"package",
                "config/nested/app.py": b"nested",
                "config/readme.txt": b"documentation",
            },
        )

        result = ConfigBootstrapper(self.app).bootstrap("app")

        self.assertEqual(self.urls, [_TREE_URL, _RAW_ROOT + "config/app.py"])
        self.assertEqual(
            (self.base / "config" / "app.py").read_bytes(),
            b"selected\r\n",
        )
        self.assertIn(("CREATED", "config/app.py"), result)
        self.assertEqual(
            {path.name for path in (self.base / "config").iterdir()},
            {"app.py"},
        )

    def testSelectionAcceptsNewNamesFromRemoteTree(self) -> None:
        """Discover selectable modules from GitHub instead of a fixed list.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Advertise a future official module absent from the current defaults.
        self._fixtures(
            {
                "config/app.py": b"unselected",
                "config/observability.py": b"future configuration",
            },
        )

        result = ConfigBootstrapper(self.app).bootstrap("observability")

        self.assertEqual(
            self.urls,
            [_TREE_URL, _RAW_ROOT + "config/observability.py"],
        )
        self.assertEqual(
            (self.base / "config" / "observability.py").read_bytes(),
            b"future configuration",
        )
        self.assertIn(("CREATED", "config/observability.py"), result)
        self.assertFalse((self.base / "config" / "app.py").exists())

    def testSelectionPreservesExistingFileWithoutBlobRequests(self) -> None:
        """Keep selected local bytes and timestamps without fetching any blob.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # A selected local file remains authoritative over the official bytes.
        self._fixtures({"config/app.py": b"official", "config/auth.py": b"auth"})
        existing = self.base / "config" / "app.py"
        existing.parent.mkdir()
        existing.write_bytes(b"custom\r\n")
        original_mtime = existing.stat().st_mtime_ns

        result = ConfigBootstrapper(self.app).bootstrap("app")

        self.assertEqual(self.urls, [_TREE_URL])
        self.assertIn(("EXISTS", "config/app.py"), result)
        self.assertEqual(existing.read_bytes(), b"custom\r\n")
        self.assertEqual(existing.stat().st_mtime_ns, original_mtime)
        self.assertFalse((self.base / "config" / "auth.py").exists())

    def testUnknownSelectionListsAvailableModulesBeforeWrites(self) -> None:
        """
        Reject unknown names and list sorted top-level Python module names.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Nested modules, package initializers and non-Python files are excluded.
        self._fixtures(
            {
                "config/observability.py": b"future",
                "config/__init__.py": b"package",
                "config/cache.py": b"cache",
                "config/nested/secret.py": b"nested",
                "config/readme.txt": b"documentation",
                "config/app.py": b"app",
            },
        )
        for selection in ["missing", "../app", "app.py", "", "__init__", "secret"]:
            with self.subTest(file=selection):
                self.urls.clear()
                bootstrapper = ConfigBootstrapper(self.app)
                with self.assertRaises(ValueError) as raised:
                    bootstrapper.bootstrap(selection)
                message = str(raised.exception)
                self.assertIn("does not exist", message)
                self.assertEqual(
                    message.split("Available options: ")[1],
                    ", ".join(sorted(CORE_CONFIG_SECTIONS | {"observability"})) + ".",
                )
                self.assertEqual(self.urls, [_TREE_URL])
                self.assertEqual(list(self.base.iterdir()), [])

    def testCommandReportsCreatedThenExistsForSelectedFile(self) -> None:
        """Pass parsed selection through handle and report both resource states.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Execute the real async command and downloader against isolated fixtures.
        self._fixtures({"config/app.py": b"app", "config/auth.py": b"auth"})
        command = BootstrapConfigCommand()
        command.setArguments({"file": "app"})
        for status in ["CREATED", "EXISTS"]:
            with (
                self.subTest(status=status),
                patch.object(command, "newLine"),
                patch.object(command, "write") as write,
                patch.object(command, "error") as error,
            ):
                self.assertEqual(run(command.handle(self.app)), 0)
                error.assert_not_called()
                rows = [call.args[0] for call in write.call_args_list]
                self.assertTrue(
                    any(status in row and "config/app.py" in row for row in rows),
                )
        self.assertEqual((self.base / "config" / "app.py").read_bytes(), b"app")
        self.assertFalse((self.base / "config" / "auth.py").exists())
        self.assertEqual(self.urls.count(_RAW_ROOT + "config/app.py"), 1)

    def testCommandWithoutFileRestoresAllConfiguration(self) -> None:
        """Retain complete restoration when the optional argument is omitted.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Empty parsed arguments preserve the original command behavior.
        self._fixtures({"config/app.py": b"app", "config/auth.py": b"auth"})
        command = BootstrapConfigCommand()
        command.setArguments({})
        with (
            patch.object(command, "newLine"),
            patch.object(command, "write"),
            patch.object(command, "error") as error,
        ):
            self.assertEqual(run(command.handle(self.app)), 0)
            error.assert_not_called()
        self.assertEqual((self.base / "config" / "app.py").read_bytes(), b"app")
        self.assertEqual((self.base / "config" / "auth.py").read_bytes(), b"auth")

    def testCommandReportsUnknownSelectionAndReturnsOne(self) -> None:
        """
        Surface unknown selections through command output and a failing code.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Remote names reach the user while validation leaves the project intact.
        self._fixtures({"config/cache.py": b"cache", "config/app.py": b"app"})
        command = BootstrapConfigCommand()
        command.setArguments({"file": "missing"})
        with (
            patch.object(command, "newLine"),
            patch.object(command, "write") as write,
            patch.object(command, "error") as error,
        ):
            self.assertEqual(run(command.handle(self.app)), 1)
            write.assert_not_called()
            error.assert_called_once()
            message = error.call_args.args[0]
            self.assertIn("does not exist", message)
            self.assertIn(", ".join(sorted(CORE_CONFIG_SECTIONS)), message)
        self.assertEqual(self.urls, [_TREE_URL])
        self.assertEqual(list(self.base.iterdir()), [])

    def testReleaseRestoresMissingSectionsFromOlderOfficialTree(self) -> None:
        """
        Restore release templates omitted from the official master manifest.

        Returns
        -------
        None
            Verify single-file recovery, local edits, and full recovery offline.
        """
        self._fixtures({"config/app.py": b"official"})
        command = BootstrapConfigCommand()
        destination = self.base / "config" / "http_client.py"
        with (
            patch.object(command, "getArgument", return_value="http_client"),
            patch.object(command, "write"),
        ):
            self.assertEqual(run(command.handle(self.app)), 0)
            self.assertEqual(self.urls, [_TREE_URL])
            source = Path(__file__).resolve().parents[4] / "config" / "http_client.py"
            self.assertEqual(destination.read_bytes(), source.read_bytes())
            destination.write_bytes(b"local settings")
            modified_at = destination.stat().st_mtime_ns
            self.assertEqual(run(command.handle(self.app)), 0)
            self.assertEqual(destination.read_bytes(), b"local settings")
            self.assertEqual(destination.stat().st_mtime_ns, modified_at)
        ConfigBootstrapper(self.app).bootstrap()
        restored = self.base / "config"
        names = {file.stem for file in restored.glob("*.py")}
        self.assertEqual(names, CORE_CONFIG_SECTIONS)
        inertia = Path(__file__).resolve().parents[4] / "config" / "inertia.py"
        self.assertEqual((restored / "inertia.py").read_bytes(), inertia.read_bytes())
        self.assertEqual((restored / "app.py").read_bytes(), b"official")
        self.assertEqual(destination.read_bytes(), b"local settings")

    def testRespectsEffectiveCustomConfigPath(self) -> None:
        """Use the application's loaded path instead of hardcoding config/.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Override the effective directory without changing the project root.
        self._fixtures({"config/app.py": b"custom destination"})
        destination = self.base / "settings" / "runtime"

        def custom_path(key: str) -> Path | None:
            """Resolve the overridden configuration path for the test application.

            Parameters
            ----------
            key : str
                Requested application path key.

            Returns
            -------
            Path | None
                Custom configuration destination, or no override for other keys.
            """
            # Override only the configuration directory.
            return destination if key == "config" else None

        self.app.path = custom_path

        result = ConfigBootstrapper(self.app).bootstrap("app")

        self.assertEqual((destination / "app.py").read_bytes(), b"custom destination")
        self.assertIn(("CREATED", "settings/runtime/app.py"), result)
        self.assertFalse((self.base / "config").exists())

    def testResolvesRelativeCustomPathAgainstApplicationBase(self) -> None:
        """Interpret relative effective paths from the project root.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Leave path resolution relative to the application base.
        self._fixtures({"config/app.py": b"relative destination"})

        def custom_path(_key: str) -> Path:
            """Return the relative configuration directory for the test application.

            Parameters
            ----------
            _key : str
                Requested application path key.

            Returns
            -------
            Path
                Relative directory to resolve against the application root.
            """
            # Exercise relative effective paths without resolving them early.
            return Path("settings")

        self.app.path = custom_path

        ConfigBootstrapper(self.app).bootstrap()

        self.assertTrue((self.base / "settings" / "app.py").is_file())

    def testNetworkFailureKeepsProjectUnchanged(self) -> None:
        """Preserve the project when the master tree cannot be downloaded.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Fail the manifest request before creating local resources.
        error_msg = "offline"
        self.responses[_TREE_URL] = URLError(error_msg)

        with self.assertRaisesRegex(RuntimeError, "offline"):  # NOSONAR
            ConfigBootstrapper(self.app).bootstrap()

        self.assertEqual(list(self.base.iterdir()), [])

    def testBlobFailureDoesNotWritePreviouslyDownloadedFiles(self) -> None:
        """Stage all remote responses before making filesystem changes.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Fail a later download after an earlier file has been staged.
        self._fixtures({"config/app.py": b"app", "config/database.py": b"database"})
        error_msg = "missing blob"
        self.responses[_RAW_ROOT + "config/database.py"] = URLError(error_msg)

        with self.assertRaisesRegex(RuntimeError, "database.py"):  # NOSONAR
            ConfigBootstrapper(self.app).bootstrap()

        self.assertEqual(list(self.base.iterdir()), [])

    def testInvalidHttpStatusIsAnError(self) -> None:
        """Reject HTTP responses even when a response body is available.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Return a body with a failing HTTP status to verify status checks.
        response = _Response(b"not found")
        response.status = 404
        bootstrapper = ConfigBootstrapper(self.app)
        with (
            patch(
                "orionis.console.commands.bootstrap._config.urlopen",
                return_value=response,
            ),
            self.assertRaisesRegex(RuntimeError, "HTTP 404"),
        ):
            bootstrapper.bootstrap()
        self.assertFalse((self.base / "config").exists())

    def testIncorrectBlobBytesAreRejected(self) -> None:
        """Check size and Git object digest to reject corrupt success responses.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Keep manifest metadata valid while corrupting raw response bytes.
        self._fixtures({"config/app.py": b"valid"})
        self.responses[_RAW_ROOT + "config/app.py"] = b"wrong"

        with self.assertRaisesRegex(RuntimeError, "verification failed"):  # NOSONAR
            ConfigBootstrapper(self.app).bootstrap()

        self.assertFalse((self.base / "config").exists())

    def testInterruptedResponseIdentifiesFailedResource(self) -> None:
        """Translate interrupted HTTP body reads into a handled download error.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Interrupt the HTTP body after response handling starts.
        error_msg = b"partial"
        with (  # NOSONAR
            patch(
                "orionis.console.commands.bootstrap._config.urlopen",
                side_effect=IncompleteRead(error_msg, 100),
            ),
            self.assertRaisesRegex(RuntimeError, "Cannot download.*master"),
        ):
            ConfigBootstrapper(self.app).bootstrap()
        self.assertEqual(list(self.base.iterdir()), [])

    def testInvalidBlobMetadataIsRejectedBeforeDownloads(self) -> None:
        """Require valid sizes and Git hashes before requesting any file bytes.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise invalid metadata fields before downloading any blobs.
        for invalid in [
            {"size": -1},
            {"size": "3"},
            {"sha": "invalid"},
            {"sha": "z" * 40},
        ]:
            with self.subTest(metadata=invalid):
                entry = _file("config/app.py", b"app")
                entry.update(invalid)
                self.responses[_TREE_URL] = _tree([entry])
                bootstrapper = ConfigBootstrapper(self.app)
                with self.assertRaisesRegex(
                    RuntimeError,
                    "Invalid metadata",
                ):
                    bootstrapper.bootstrap()
        self.assertEqual(self.urls, [_TREE_URL] * 4)
        self.assertEqual(list(self.base.iterdir()), [])

    def testInvalidTreeResponsesAreRejected(self) -> None:
        """Handle malformed, missing and truncated manifests explicitly.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Reject invalid manifests before making filesystem changes.
        manifests = [
            b"invalid json",
            b"[]",
            b"{}",
            b'{"truncated":true,"tree":[]}',
            _tree([]),
        ]
        for manifest in manifests:
            with self.subTest(manifest=manifest):
                self.responses[_TREE_URL] = manifest
                with self.assertRaises(RuntimeError):  # NOSONAR
                    ConfigBootstrapper(self.app).bootstrap()
        self.assertFalse((self.base / "config").exists())

    def testRemoteTraversalAndLinksAreRejectedBeforeWrites(self) -> None:
        """Validate portable paths and refuse remote symlinks or submodules.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Exercise traversal paths and Git entry types that can escape config.
        unsafe = [
            "config/../escape.py",
            "config/cache/../../escape.py",
            "config//escape.py",
            "config/./escape.py",
            "config/C:/escape.py",
            "config/cache\\escape.py",
            "config/escape\0.py",
        ]
        for path in unsafe:
            with self.subTest(path=path):
                self.responses[_TREE_URL] = _tree([_file(path, b"content")])
                with self.assertRaisesRegex(RuntimeError, "Unsafe remote"):  # NOSONAR
                    ConfigBootstrapper(self.app).bootstrap()
        for kind, mode in [("blob", "120000"), ("commit", "160000")]:
            with self.subTest(mode=mode):
                entry = _file("config/linked", b"outside")
                entry.update(type=kind, mode=mode)
                self.responses[_TREE_URL] = _tree([entry])
                with self.assertRaisesRegex(RuntimeError, "Unsafe remote"):  # NOSONAR
                    ConfigBootstrapper(self.app).bootstrap()
        self.assertEqual(list(self.base.iterdir()), [])

    def testDuplicateRemotePathsAreRejected(self) -> None:
        """Reject duplicate and platform-dependent case collisions.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Compare paths case-insensitively to model portable destinations.
        self.responses[_TREE_URL] = _tree(
            [
                _file("config/app.py", b"first"),
                _file("config/APP.py", b"second"),
            ],
        )

        with self.assertRaisesRegex(RuntimeError, "Unsafe remote"):  # NOSONAR
            ConfigBootstrapper(self.app).bootstrap()

        self.assertFalse((self.base / "config").exists())

    def testExistingDirectoryCannotStandInForAConfigFile(self) -> None:
        """Report a conflicting local resource instead of announcing success.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Place a directory where the manifest requires a regular file.
        self._fixtures({"config/app.py": b"official"})
        (self.base / "config" / "app.py").mkdir(parents=True)

        with self.assertRaisesRegex(OSError, "not a regular file"):  # NOSONAR
            ConfigBootstrapper(self.app).bootstrap()

        self.assertTrue((self.base / "config" / "app.py").is_dir())

    def testLocalDirectoryLinkCannotEscapeConfig(self) -> None:
        """Protect the config boundary from preexisting links to outside paths.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        # Link a nested destination outside the effective configuration root.
        self._fixtures({"config/nested/app.py": b"official"})
        outside = self.base / "outside"
        outside.mkdir()
        config = self.base / "config"
        config.mkdir()
        link = config / "nested"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Creating symlinks is unavailable: {error}")

        with self.assertRaisesRegex(OSError, "Unsafe configuration path"):  # NOSONAR
            ConfigBootstrapper(self.app).bootstrap()

        self.assertEqual(list(outside.iterdir()), [])


if __name__ == "__main__":
    # Run this module directly with the standard unittest runner.
    unittest.main()
