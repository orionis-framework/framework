# Configuring disks, publication, and drivers

[Storage index](README.md) · [API reference](api-reference.md) · [Español](../es/disks-and-drivers.md)

## Configure disks and credentials

The shipped configuration supports names `local`, `public`, `s3`, `azure`, and `gcs`. A disk name selects an entry; its `driver` attribute selects the implementation. `local` and `public` use the same local driver with different roots. You can also assign the `memory` driver to an existing entry for an isolated environment.

`FILESYSTEM_DISK` selects the default (`local` unless overridden). Stock
`Filesystems.default` accepts the five conventional disk names, not an
arbitrary driver name. `Disks` converts mappings for its five declared
entries into configuration entities. A raw extra dictionary named `archive`
is not normalized into one of those entities: the manager reads `driver` as
an attribute. To try a custom driver, use a conventional entry as below.
Built-in driver identifiers are `local`, `memory`, `aws`/`s3`, `azure` and
`gcs`/`google`. `public` is a disk name, not a driver identifier.

| Provider | Orionis extra | Consumed settings / defaults |
|---|---|---|
| Local | none | `LOCAL_PATH=storage/app/private`; public uses `PUBLIC_PATH=storage/app/public`, `PUBLIC_URL=/static`. Relative roots are anchored to `app.basePath`. |
| S3 | `s3` (`boto3`) | `S3_KEY`, `S3_SECRET`, `S3_BUCKET` default to empty; `S3_REGION=us-east-1`, `S3_URL=None`, `S3_ENDPOINT=None`, `S3_USE_PATH_STYLE_ENDPOINT=False`. |
| Azure Blob | `azure` (`azure-storage-blob`) | `AZURE_CONNECTION_STRING` or `AZURE_ACCOUNT_NAME`/`AZURE_ACCOUNT_KEY`, plus `AZURE_CONTAINER` (empty by default); `AZURE_URL=None`. |
| GCS | `gcs` (`google-cloud-storage`) | `GCS_PROJECT_ID` and `GCS_BUCKET` default to empty; `GCS_KEY_FILE=None` uses SDK default credentials; `GCS_URL=None`. |

The [package manifest](../../../../pyproject.toml) defines the supported SDK
versions and the aggregate `storage` extra. Empty settings are placeholders.
Constructing a cloud driver does not validate connectivity; SDK clients are
initialized lazily under a lock. A missing optional SDK raises
`MissingStorageDependencyException` when needed. Authentication, permissions
and retries depend on the SDK/service. By contrast, first resolving a local
disk constructs its driver and creates the root directory if needed.

### Visibility and publication

`url()` builds a location: it neither grants permission nor creates a server static route. Local/memory require `base_url`; cloud can derive URLs from provider settings or a configured base. Keep confidential files on private storage and authorize every download.

`temporaryUrl(expires_in=3600)` supports signing on S3, Azure, and GCS, subject to credentials. Local and memory raise `UnsupportedStorageOperationException`. Azure requires an account key for SAS and has no per-blob ACL: writes ignore visibility and `setVisibility()` explicitly fails; configure container access. S3/GCS require bucket policies that permit the requested ACL. A valid URL does not prove existence, application-user authorization, or public access.

### Register a driver

Implement `IStorageDriver` and register a synchronous `factory(config)` during boot before first use. `extend()` can override built-in names and clears cached disks; retained disk references continue to use the previous driver. Do not mutate the registry during concurrent requests. The factory receives no application argument and is not awaited: explicitly capture dependencies when needed.

This example registers a custom-named memory driver for the existing `local` entry without creating files:

```python
import asyncio
from pathlib import Path
from orionis.storage import MemoryStorageDriver, StorageManager


class App:
    basePath = Path.cwd()

    def config(self, name: str) -> dict:
        return {
            "default": "local",
            "disks": {"local": {"driver": "scratch", "path": "unused"}},
        }


async def main() -> None:
    manager = StorageManager(App())
    manager.extend("scratch", lambda config: MemoryStorageDriver())
    file = await manager.disk().put("check.txt", "ok")
    assert await file.read() == b"ok"


asyncio.run(main())
```

## Integration with Orionis

When the deferrable `StorageProvider` boots, it binds `IStorageManager` as a singleton and pins the `Storage` facade. Application boot alone need not load a deferred provider; call `await Storage.pin()` before the first synchronous `Storage.disk()` access. The HTTP layer buffers/spools multipart files; `StorageManager.uploaded()` wraps them without coupling storage drivers to requests. Schema file/image rules understand the uploaded-file contract.

Public local disks normally pair `PUBLIC_URL=/static` with the application's static-file routing. Storage configuration does not create a public route automatically in isolation; routing and deployment must expose the matching directory intentionally.

The [stock configuration](../../../../config/filesystems.py) supplies those
defaults; configure credentials outside source control. The mail composer
also resolves attachments by logical disk and path through `IStorageManager`.



### Use the application facade

```python
from orionis.support.facades import Storage


async def publish_manifest() -> str:
    await Storage.pin()
    file = await Storage.disk("public").put(
        "build/manifest.json",
        '{"version": 1}',
        visibility="public",
    )
    return await file.url()
```

## Errors and edge cases

- Invalid or escaping paths raise `StoragePathException`; missing files raise `StorageFileNotFoundException` where the operation requires existence.
- Local permission and I/O failures propagate as their original `PermissionError`/`OSError`, including in existence checks and listings. Only absent or non-directory paths use the operation's documented missing-path result, such as `False`, an empty list, or `StorageFileNotFoundException`.
- Unsupported features such as local signed URLs raise `UnsupportedStorageOperationException` instead of returning misleading data.
- Unknown disks and drivers raise `DiskNotFoundException` and `DriverNotSupportedException`.
- Copy/move targets are normalized; overwrite semantics follow the driver contract and backend behavior.
- `mimeType()` is inference/provider metadata, not content validation. Hash/checksum support and ETag meaning vary by provider.
- Cloud listing is subject to provider consistency, pagination, credentials, and network failures. S3 batch deletion checks per-object failures and raises the SDK's `ClientError`; some objects may already have been deleted.
- Cloud moves to a different key copy first and delete the source second.
  If deletion fails, both keys can remain. Azure may report `private` when
  reading container access policy fails; do not use that metadata as proof
  of an access-control decision.
- Open streams must be closed; write streams may publish data during close/flush.



## Concurrency and limits

Each manager constructs and publishes one disk instance per name, including concurrent calls from threads. This does not make an async driver usable across event loops. Local `write()` and `writeStream()` publish with unique temporary files and replacement: readers do not observe mixed bytes, but concurrent writers follow final-replacement semantics. An `exists()` then `write()` sequence does not guarantee create-if-absent. Memory is ephemeral and does not synchronize threads or processes. Cloud drivers depend on their SDK, network, and service consistency.

There are no multi-file transactions, business locks, or common compare-and-swap operation. Coordinate same-key work in application code. Bound size, temporary disk use, and concurrency: spooling protects RAM at the cost of local I/O and does not make work unlimited.


## Compatibility

All built-in drivers implement `IStorageDriver`, but provider capabilities differ: public ACLs, signed URLs, creation times, ETags, checksums, and directory semantics are not universally equivalent. Storage input paths and `file.path()` use canonical POSIX-style strings relative to the disk root, including on Windows. Local files also expose `absolutePath()` with native filesystem separators and `relativePath()` relative to `app.basePath` with `/` separators. Custom drivers inherit unsupported-operation errors for these optional methods until they provide an implementation.

Legacy `normalizePath` and `normalizeFilePath` remain lazy aliases; new code should use snake_case names.

## Implementation reference for extensions

| Path | Responsibility |
|---|---|
| `manager.py`, `provider.py` | Config validation, lazy disk construction, custom drivers, facade lifecycle. |
| `disk.py`, `file.py`, `directory.py` | High-level backend-neutral domain API. |
| `stream.py`, `uploaded_file.py` | Async binary handles and HTTP upload adaptation. |
| `paths.py` | Canonical root-relative path normalization and traversal rejection. |
| `drivers/local.py`, `drivers/memory.py` | Built-in local and ephemeral implementations. |
| `drivers/s3.py`, `drivers/azure.py`, `drivers/gcs.py` | Lazy optional cloud integrations. |
| `entities/file_info.py`, `enums/visibility.py` | Metadata snapshot and visibility values. |
| `contracts/`, `exceptions.py` | Replaceable interfaces and typed storage failures. |

---

[Index](README.md) · [http](../../../http/docs/en/README.md) · [container](../../../container/docs/en/README.md) · [mail](../../../mail/docs/en/README.md)
