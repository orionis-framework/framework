# Caching source-derived artifacts

Use `FileBasedCache` for one dictionary derived from source files, such
as compiled configuration or route metadata. Its methods do synchronous
filesystem work and can run during startup without booting a cache
provider. For namespaced values with per-key expiration, use an
[application cache store](caching-values.md).

## API and rebuild flow

Import `FileBasedCache` from `orionis.cache` or its defining module,
`orionis.cache.file_based_cache`. The constructor resolves `path` once
and creates the directory and its parents if needed. `path` must be a
`Path`, and `filename` must be a string. Wrong argument types raise
`TypeError`. An empty name, `.`, `..`, a slash or backslash, a colon,
or NUL raises `ValueError`. Use absolute `Path`
objects for monitored sources, particularly if your process changes its
working directory.

```text
FileBasedCache(
    path: Path,
    filename: str,
    monitored_dirs: list[Path] | None = None,
    monitored_files: list[Path] | None = None,
)
FileBasedCache.get() -> dict | None
FileBasedCache.save(data: dict) -> tuple[int, str]
FileBasedCache.clear() -> bool
```

- `get()` returns the stored dictionary, including a valid empty
  dictionary, when the version and source fingerprint match. An absent,
  empty or unreadable file, or a decoded artifact with an invalid
  envelope, metadata or data section, yields `None`.
- `save(data)` accepts a dictionary of supported values and returns
  `(FileBasedCache.CACHE_VERSION, source_hash)`. It skips publication
  when the version and fingerprint match and `Serializer.equivalent`
  finds matching encoded values. The current version is `1`.
- `clear()` removes the file and returns `True`, or `False` if it has
  already gone. Other filesystem errors propagate.

`IFileBasedCache` is importable from `orionis.cache.contracts` or
`orionis.cache.contracts.file_based_cache`. It defines these three synchronous
methods. `FileBasedCache` implements the same interface structurally.
Use that interface when supplying a substitute and avoid relying on
`isinstance(cache, IFileBasedCache)` for the built-in class.

On a miss, rebuild from the current inputs, save and use the computed
dictionary. The example opens a fresh instance at each lookup so it can
observe a source edit without waiting for fingerprint memoization.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from orionis.cache import FileBasedCache


with TemporaryDirectory() as directory:
    root = Path(directory)
    source = root / "feature.py"
    source.write_text("VALUE = 1\n", encoding="utf-8")

    def artifact() -> FileBasedCache:
        return FileBasedCache(root / "compiled", "index", monitored_files=[source])

    def load_index() -> dict:
        cache = artifact()
        result = cache.get()
        if result is None:
            result = {"source_size": source.stat().st_size}
            version, fingerprint = cache.save(result)
            assert version == FileBasedCache.CACHE_VERSION
            assert fingerprint
        return result

    before = load_index()
    assert artifact().get() == before

    source.write_text("VALUE = 200\n", encoding="utf-8")
    assert artifact().get() is None
    assert load_index()["source_size"] > before["source_size"]
    assert artifact().clear() is True
    assert artifact().clear() is False
```

## Fingerprints and publication

Monitored directories are searched recursively for `*.py`. List other
inputs, such as `.env`, individually in `monitored_files`. The fingerprint
sorts and deduplicates resolved paths, excludes the cache file and
includes absolute path, nanosecond modification time and size. Missing
inputs are omitted. Edits that preserve both size and modification time
can escape detection. Moving the source tree changes the stored paths.

Each instance memoizes the fingerprint for 0.5 seconds while continuing
to read the artifact file on every `get()`. The interval controls when
sources are rescanned. The artifact remains usable as long as its
version and fingerprint match. If a source disappears between collection
and `stat()`, a filesystem error can propagate. Rebuild or retry at a
point where the sources are stable.

Publication stages bytes in a unique sibling file and replaces the
target. Separate instances using the same path and name can read each
other's output. They can also compute competing results, and the last
successful replacement wins. If source edits and compilation can happen
at the same time, coordinate them to keep the output and the fingerprint
consistent. Build exclusivity and crash durability require their own
coordination.

## Typed artifact serialization

`Serializer` in `orionis.cache.serializer` encodes tagged JSON. It
supports primitives and nested lists and dictionaries, `bytes`, `Path`,
dates and times, `timedelta`, `Decimal`, `UUID`, complex numbers, tuples,
sets, frozensets, enums, types and `MISSING`. Use string dictionary
keys and reserve `__type__` and `__value__` for the serializer. Enum values
are encoded recursively. Enums and types must be importable under their
original dotted names, including importable nested definitions.

For `datetime` and `time` the format preserves a named `ZoneInfo` and
`fold` when present. Older ISO-only values remain readable with their
encoded offset. `equivalent` compares encoded values, so the zone name
or fold can distinguish datetimes that otherwise compare equal.

```text
Serializer.equivalent(left: Any, right: Any) -> bool
Serializer.dumps(data: Any, indent: int | None = None) -> str
Serializer.loads(raw: str | bytes) -> Any
Serializer.dumpToFile(data: Any, file_path: Path) -> None
Serializer.loadFromFile(file_path: Path) -> Any
```

Keep serialized artifacts in a trusted directory. Decoding type and enum
references can import modules by name. The format supplies neither
authentication nor encryption. `loadFromFile` returns `None` for absent,
empty or unreadable files and reports non-missing read errors to the
active failure runtime when available. Invalid JSON raises
`msgspec.DecodeError`, an unknown type tag raises `ValueError`, and names
that can no longer be resolved can raise `ImportError` or `AttributeError`.
Both `get()` and `save()`
decode existing content, so an undecodable artifact may need `clear()`
before it can be rebuilt. A decoded artifact with a malformed envelope
can be replaced by `save()`. Unsupported values raise `TypeError` on
serialization. When calling `dumpToFile` directly, create the parent
directory first. On Windows, a temporary access, sharing or lock violation
during atomic replacement triggers up to five retries over 155 ms of total
backoff. If replacement still fails, the error propagates and the previous
artifact remains in place.

## Framework usage

`Application.compile(path=None, invalidation_paths=None)` enables local
compiled bootstrap state. Its default directory under the application
is `storage/framework/cache`. The sample bootstrap instead selects
`storage/framework/bootstrap` and lists `.env` separately from
monitored directories. The framework uses separate files for `config`,
CLI `commands` and compiled `routes`, including WebSocket and Hub route
descriptors. Route metadata gets a separate format-version check.
Realtime Hub method dispatch uses its own in-process metadata cache.
[Sample bootstrap](../../../../bootstrap/app.py) ·
[Deployment and bootstrap](../../../foundation/docs/en/deployment-and-reference.md) ·
[Command loader](../../../console/core/loader.py) ·
[Route loader](../../../http/routes/loader.py) ·
[Realtime dispatch](../../../realtime/metadata.py)

[Index](README.md) · [Implementation](../../file_based_cache.py) ·
[Serializer](../../serializer.py) · [Artifact tests](../../../../tests/cache/test_artifact_regressions.py)
