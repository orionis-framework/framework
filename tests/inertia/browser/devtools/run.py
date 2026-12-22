"""Run the pinned, unmodified Chromium DevTools extension against Orionis."""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
BROWSER = HERE.parent
URL = (
    "https://github.com/inertiajs/inertia-devtools/releases/download/v0.9.0/"
    "inertia-devtools-extension-chrome-0.9.0.zip"
)
DIGEST = "766e0c940d5f93a9d3347fce39762b1a13b9e0c631af310bdce2b26af6d1fc63"


def install(archive: Path, target: Path) -> None:
    """Check the official release digest before extracting any files.

    Parameters
    ----------
    archive : Path
        Downloaded extension bundle to verify.
    target : Path
        Destination directory for the unpacked extension.

    Returns
    -------
    None
        Extract the verified extension into the temporary profile directory.
    """
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        msg = "Unexpected Inertia DevTools 0.9.0 archive."
        raise ValueError(msg)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(target)


def main() -> None:
    """Use fresh browser state and an ephemeral application per invocation.

    Returns
    -------
    None
        Run the panel checks with isolated extension and application state.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, help="Local official Chrome ZIP")
    args = parser.parse_args()
    node = shutil.which("node")
    if not node:
        msg = "Node is required."
        raise RuntimeError(msg)
    with tempfile.TemporaryDirectory(prefix="orionis-tools-") as directory:
        root = Path(directory)
        zip_path = args.zip
        if not zip_path:
            zip_path = root / "extension.zip"
            response = httpx.get(URL, follow_redirects=True, timeout=45)
            response.raise_for_status()
            zip_path.write_bytes(response.content)
        install(zip_path, root / "extension")
        (root / "app").mkdir()
        for file in (BROWSER / "fixture").glob("*.py"):
            shutil.copyfile(file, root / "app" / file.name)
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {
                "PATH",
                "SYSTEMROOT",
                "USERPROFILE",
                "HOME",
                "LOCALAPPDATA",
                "TEMP",
                "TMP",
                "TMPDIR",
                "SYSTEMDRIVE",
                "PATHEXT",
                "COMSPEC",
                "PLAYWRIGHT_BROWSERS_PATH",
            }
        }
        env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env["PATH"]])
        env["LAB"] = str(root)
        subprocess.run(  # noqa: S603 - fixed CLI and isolated environment
            [
                node,
                str(BROWSER / "node_modules/@playwright/test/cli.js"),
                "test",
                "--config=playwright.config.mjs",
            ],
            check=True,
            cwd=HERE,
            env=env,
        )


if __name__ == "__main__":
    main()
