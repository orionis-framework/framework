# ruff: noqa: S603, T201
# Stream trusted repository commands and progress to the terminal.
"""Build and validate the API reference for the current checkout."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, cast
from urllib.parse import quote, urlsplit
from uuid import uuid4
from tools.pydoctor.validate import missing_artifacts

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from typing import IO

if os.name == "nt":
    import msvcrt
else:
    import fcntl

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SITE_URL = "https://api.orionis-framework.com/"


@contextmanager
def checkout_lock() -> Iterator[None]:
    """Serialize maintenance operations on this checkout.

    Yields
    ------
    None
        Exclusive access until the process exits or releases the lock.
    """
    key = hashlib.sha256(os.fsencode(os.path.normcase(ROOT))).hexdigest()
    lock_path = Path(tempfile.gettempdir()) / f"orionis-maintenance-{key}.lock"
    with lock_path.open("a+b") as handle:
        try:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            msg = f"No se pudo obtener el bloqueo de mantenimiento de {ROOT}: {exc}"
            raise RuntimeError(msg) from exc
        yield


def docs_source_ref() -> str | None:
    """Select a Git revision for the generated source links.

    Returns
    -------
    str or None
        URL-escaped branch for pending source changes, otherwise the HEAD
        commit ID. Return None when the revision is unavailable.
    """
    executable = shutil.which("git")
    if not executable:
        return None

    def git(*args: str) -> str:
        """Read optional Git metadata as UTF-8.

        Parameters
        ----------
        *args : str
            Git subcommand and its individual arguments.

        Returns
        -------
        str
            Command output without trailing line breaks, or an empty string on failure.
        """
        result = subprocess.run(
            [executable, "--no-optional-locks", *args],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        return result.stdout.rstrip("\r\n") if result.returncode == 0 else ""

    revision = git("rev-parse", "--verify", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40,64}", revision):
        return None
    if git("status", "--porcelain", "--untracked-files=normal", "--", "orionis/"):
        ref = git("symbolic-ref", "--quiet", "HEAD")
        if ref.startswith("refs/heads/"):
            return quote(ref.removeprefix("refs/heads/"), safe="/")
    return revision


def docs_site_prefix(site_url: str) -> str:
    """Normalize the HTTPS base URL used in sitemap and robots entries.

    Parameters
    ----------
    site_url : str
        Public HTTPS URL of the documentation site or its subdirectory.

    Returns
    -------
    str
        Base URL with an escaped path and a final slash.
    """
    parts = urlsplit(site_url)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or "@" in parts.netloc
        or re.search(r"[?#\\\x00-\x1f\x7f]", site_url)
        or any(char.isspace() for char in parts.netloc)
    ):
        msg = "Use an absolute HTTPS site URL without credentials, query or fragment."
        raise ValueError(msg)
    # Accessing port also validates its syntax and range.
    _ = parts.port
    path = quote(parts.path.rstrip("/"), safe="/%:@!$&'()*+,;=-._~")
    return f"https://{parts.netloc}{path}/"


def docs_is_link(info: os.stat_result) -> bool:
    """Detect symbolic links and Windows reparse points without following them.

    Parameters
    ----------
    info : os.stat_result
        Metadata returned by lstat for the directory entry.

    Returns
    -------
    bool
        True for a symbolic link or Windows reparse point.
    """
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
    )


def docs_check_link(link: Path, regular: set[Path], *, portable: bool) -> None:
    """Validate a direct file link and keep staged aliases portable.

    Parameters
    ----------
    link : pathlib.Path
        Symbolic link in the documentation tree.
    regular : set of pathlib.Path
        Regular files found while walking the same tree.
    portable : bool
        Copy the target over aliases that would break when the tree moves.

    Returns
    -------
    None
    """
    raw_target = link.readlink()
    # Normalize this already-absolute path without resolving an intermediate link.
    raw_path = os.path.normpath(link.parent / raw_target)
    if os.name == "nt":
        # readlink uses the Windows extended-length spelling for absolute paths.
        raw_path = (
            "\\\\" + raw_path[8:]
            if raw_path.startswith("\\\\?\\UNC\\")
            else raw_path.removeprefix("\\\\?\\")
        )
    target = Path(raw_path)
    if target not in regular or link.resolve(strict=True) != target:
        msg = f"Expected a direct file link inside the documentation tree: {link}"
        raise RuntimeError(msg)
    if portable and raw_target != Path(os.path.relpath(target, link.parent)):
        # Keep absolute aliases valid after moving this site out of staging.
        link.unlink()
        shutil.copyfile(target, link)


def docs_files(directory: Path, *, portable: bool = False) -> set[Path]:
    """Inspect the tree and allow only direct links to regular files within it.

    Parameters
    ----------
    directory : pathlib.Path
        Root of the published or staged documentation tree.
    portable : bool, optional
        Convert aliases that depend on the staging location into regular files.

    Returns
    -------
    set of pathlib.Path
        Absolute paths to regular files and validated file aliases.
    """
    root_info = directory.lstat()
    if docs_is_link(root_info) or not stat.S_ISDIR(root_info.st_mode):
        msg = f"Expected a local documentation directory: {directory}"
        raise RuntimeError(msg)
    regular = set()
    links = []
    pending = [directory]
    while pending:
        for entry in pending.pop().iterdir():
            info = entry.lstat()
            if stat.S_ISLNK(info.st_mode):
                links.append(entry)
            elif docs_is_link(info):
                msg = f"Unexpected reparse point: {entry}"
                raise RuntimeError(msg)
            elif stat.S_ISDIR(info.st_mode):
                pending.append(entry)
            elif stat.S_ISREG(info.st_mode):
                regular.add(entry)
            else:
                msg = f"Unexpected documentation file type: {entry}"
                raise RuntimeError(msg)
    for link in links:
        docs_check_link(link, regular, portable=portable)
    return regular.union(links)


def _trim_template_whitespace(files: set[Path]) -> None:
    """Remove trailing indentation from the generated HTML templates.

    Parameters
    ----------
    files : set[pathlib.Path]
        Files checked by ``docs_files`` in the temporary site.

    Returns
    -------
    None
        Rewrite changed pages before site validation. Keep the original line
        endings and all whitespace in code, input and embedded assets.
    """
    # Pydoctor emits blank indented lines and spaces after closing brackets.
    # Match entire literal blocks first to keep their contents byte-for-byte.
    template = re.compile(
        rb"<(pre|code|textarea|script|style)\b.*?</\1\s*>"
        rb"|(?:^|(?<=>))[ \t]+(?=\r?$)",
        re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    for page in files:
        if page.suffix != ".html" or page.is_symlink():
            continue
        original = page.read_bytes()
        cleaned = template.sub(lambda match: match[0].rstrip(b" \t"), original)
        if cleaned != original:
            page.write_bytes(cleaned)


def docs_retry(operation: Callable[[], object]) -> None:
    """Retry transient Windows sharing and locking errors.

    Parameters
    ----------
    operation : callable
        Filesystem operation to repeat after a transient lock error.

    Returns
    -------
    None
    """
    for delay in range(1, 6):
        try:
            operation()
        except OSError as error:
            if getattr(error, "winerror", None) not in (32, 33):
                raise
            time.sleep(0.2 * delay)
        else:
            return
    operation()


def docs_remove_stage(stage: Path) -> None:
    """Remove the temporary build tree while respecting links and read-only files.

    Parameters
    ----------
    stage : pathlib.Path
        Temporary build directory created in the project root.

    Returns
    -------
    None
    """
    if (
        stage.parent != ROOT
        or stage.resolve().parent != ROOT
        or not stage.name.startswith(".docs-build-")
        or docs_is_link(stage.lstat())
    ):
        msg = f"Unexpected documentation cleanup path: {stage}"
        raise RuntimeError(msg)

    def handle_readonly(
        operation: Callable[[str], object],
        name: str,
        error: BaseException,
    ) -> None:
        """Retry deletion of a read-only Windows file owned by this tree.

        Parameters
        ----------
        operation : callable
            Removal operation reported by shutil.rmtree.
        name : str
            Path where the removal failed.
        error : BaseException
            Original error to propagate if the operation cannot be retried.

        Returns
        -------
        None
        """
        path = Path(name)
        info = path.lstat()
        if (
            os.name != "nt"
            or not isinstance(error, PermissionError)
            or docs_is_link(info)
            or operation not in (os.unlink, os.rmdir)
            or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1)
            or info.st_mode & stat.S_IWRITE
        ):
            raise error
        path.chmod(info.st_mode | stat.S_IWRITE)
        operation(name)

    docs_retry(lambda: shutil.rmtree(stage, onexc=handle_readonly))


def docs_write_crawlers(site: Path, files: set[Path], prefix: str) -> None:
    """Write the sitemap and crawler rules for a complete staged site.

    Parameters
    ----------
    site : pathlib.Path
        Staging directory that receives sitemap.xml and robots.txt.
    files : set of pathlib.Path
        Validated files from which to select HTML pages.
    prefix : str
        Normalized public HTTPS URL ending in a slash.

    Returns
    -------
    None
    """
    pages = sorted(
        file.relative_to(site).as_posix() for file in files if file.suffix == ".html"
    )
    if not pages:
        msg = "Cannot create a sitemap without HTML pages."
        raise RuntimeError(msg)
    # The sitemap protocol identifies this XML namespace with a literal HTTP URI.
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"  # NOSONAR(S5332)
    urls = ET.Element("urlset", xmlns=namespace)
    for page in pages:
        ET.SubElement(ET.SubElement(urls, "url"), "loc").text = prefix + quote(
            page,
            safe="/",
        )
    ET.indent(urls)
    rules = "".join(
        f"User-agent: {bot}\nAllow: /\n\n"
        for bot in (
            "OAI-SearchBot",
            "GPTBot",
            "ChatGPT-User",
            "*",
        )
    )
    # Replace entries themselves so a generated hard link cannot redirect writes.
    for name, data in (
        ("sitemap.xml", ET.tostring(urls, encoding="utf-8", xml_declaration=True)),
        ("robots.txt", (rules + f"Sitemap: {prefix}sitemap.xml\n").encode("utf-8")),
    ):
        target = site / name
        target.unlink(missing_ok=True)
        with target.open("xb") as stream:
            stream.write(data)


def docs_logged(command: list[str], log: IO[str]) -> None:
    """Stream one documentation command to the console and the shared build log.

    Parameters
    ----------
    command : list of str
        uv command line for Pydoctor or the HTML validator.
    log : text stream
        Open build log that receives combined standard output and error.

    Returns
    -------
    None
    """
    with subprocess.Popen(
        command,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        encoding="utf-8",
        errors="replace",
    ) as process:
        # stdout=PIPE with a text encoding guarantees a readable text stream.
        for line in cast("IO[str]", process.stdout):
            log.write(line)
            print(line, end="", flush=True)
        if code := process.wait():
            msg = f"{command[5]} failed with code {code}. Build log: {log.name}"
            raise RuntimeError(msg)


def docs_check_artifacts(site: Path) -> None:
    """Require every search index, inventory and crawler file before publishing.

    Parameters
    ----------
    site : pathlib.Path
        Generated site whose required files must exist and contain data.

    Returns
    -------
    None
    """
    if missing := missing_artifacts(site):
        msg = f"Missing, empty or unreadable files in {site}: {', '.join(missing)}"
        raise RuntimeError(msg)


def docs_preserve_cname(docs: Path, site: Path) -> None:
    """Validate the previous tree and copy its custom domain byte for byte.

    Parameters
    ----------
    docs : pathlib.Path
        Previous site containing the optional CNAME file.
    site : pathlib.Path
        Staging directory that receives the domain file.

    Returns
    -------
    None
    """
    old_files = docs_files(docs)
    cname = docs / "CNAME"
    if os.path.lexists(cname):
        if cname not in old_files:
            msg = "Expected docs/CNAME to be a file."
            raise RuntimeError(msg)
        target = site / "CNAME"
        if os.path.lexists(target) and docs_is_link(target.lstat()):
            msg = "Pydoctor generated a linked CNAME."
            raise RuntimeError(msg)
        target.unlink(missing_ok=True)
        with target.open("xb") as stream:
            stream.write(cname.read_bytes())


def build_docs(site_url: str) -> None:
    """Build, validate, and publish the Orionis API documentation.

    Parameters
    ----------
    site_url : str
        Absolute HTTPS base URL of the published API reference.

    Returns
    -------
    None
    """
    prefix = docs_site_prefix(site_url)
    config = ROOT / "pyproject.toml"
    with config.open("rb") as stream:
        version = tomllib.load(stream)["project"]["version"]
    docs = ROOT / "docs"
    # A same-volume rename retains Windows ACLs. Inherit the checkout's
    # permissions here so the published site stays readable by other users.
    stage = ROOT / f".docs-build-{uuid4().hex}"
    stage.mkdir()
    site = stage / "site"
    backup = stage / "previous"
    published = False
    try:
        site.mkdir()
        uv_python = ["uv", "run", "--no-sync", "python", "-m"]
        generate = [
            *uv_python,
            "pydoctor",
            "--config",
            str(config),
            "--project-version",
            version,
            "--project-base-dir",
            str(ROOT),
            "--html-output",
            str(site),
            "--warnings-as-errors",
        ]
        revision = docs_source_ref()
        if revision:
            generate.extend(
                [
                    "--html-viewsource-base",
                    f"https://github.com/orionis-framework/framework/tree/{revision}",
                ],
            )
        with tempfile.NamedTemporaryFile(
            prefix="orionis-docs-",
            suffix=".log",
            mode="w",
            encoding="utf-8",
            delete=False,
        ) as log:
            print(
                f"Building Orionis {version} API documentation. Build log: {log.name}",
                flush=True,
            )
            docs_logged(generate, log)
            files = docs_files(site, portable=True)
            _trim_template_whitespace(files)
            docs_logged(
                [*uv_python, "tools.pydoctor.validate", str(site)],
                log,
            )
        docs_write_crawlers(site, files, prefix)
        docs_check_artifacts(site)
        if os.path.lexists(docs):
            docs_preserve_cname(docs, site)
        try:
            if os.path.lexists(docs):
                docs_retry(lambda: docs.rename(backup))
            docs_retry(lambda: site.rename(docs))
            published = True
        except BaseException:
            if backup.exists() and not os.path.lexists(docs):
                docs_retry(lambda: backup.rename(docs))
            raise
    finally:
        if not published and backup.exists():
            print(
                f"Documentation rollback incomplete. Recovery files: {backup}",
                file=sys.stderr,
            )
        else:
            docs_remove_stage(stage)
    print(f"API documentation generated successfully. Open: {docs / 'index.html'}")


def main() -> int:
    """Build the validated Pages site in the checkout's docs directory.

    Returns
    -------
    int
        Zero after replacing the site or one when the build fails.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--site-url",
        type=docs_site_prefix,
        default=DEFAULT_SITE_URL,
        help="Public HTTPS URL for the sitemap and crawler rules.",
    )
    options = parser.parse_args()
    try:
        with checkout_lock():
            build_docs(options.site_url)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
