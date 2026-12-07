# Storage API reference

[Manual](README.md) · [Español](../es/api-reference.md)

## Imports and selection

| Import from | Public names |
| --- | --- |
| `orionis.support.facades` | `Storage`: facade for the application's manager. |
| `orionis.storage` | `StorageManager`, `Disk`, `File`, `Directory`, `FileInfo`, `Visibility`, `AsyncStream`, `UploadedFile`; `LocalStorageDriver`, `MemoryStorageDriver`, `S3StorageDriver`, `AzureStorageDriver`, `GoogleStorageDriver`. |
| `orionis.storage.contracts` | `IStorageManager`, `IStorageDriver`, `IDisk`, `IFile`, `IDirectory`, `IStorageStream`, `IUploadedFile`. |
| `orionis.storage.exceptions` | `StorageException` and its storage-specific subclasses. Native and SDK failures are not all wrapped in this base. |

Use `await Storage.pin()` before first synchronous facade access, or obtain
the manager with `await Storage.resolve()` and use it directly. The manager's
`disk(name=None) -> IDisk`, `default() -> IDisk`, `uploaded(source) -> IUploadedFile`
and `extend(driver, factory) -> None` are **synchronous**. For standalone
work use `Disk(name, driver)`; memory is isolated per driver instance.

## Disk and references

| Call | Return |
| --- | --- |
| `disk.name()` / `disk.file(path)` / `disk.directory(path="")` | `str` / `IFile` / `IDirectory`. Synchronous; `""` denotes the root directory, never a file. |
| `await disk.put(path, contents, visibility=None)` | `IFile`. `contents` is `bytes` or `str`; built-in drivers encode strings as UTF-8. |
| `await disk.exists(path)` / `await disk.delete(path)` | `bool` for a **file**; use a directory reference for directory operations. |
| `await disk.copy(source, target)` / `await disk.move(source, target)` | Destination `IFile` on that disk. |
| `file.path()` / `directory.path()` | Canonical root-relative `str`. For local files, `absolutePath()` and `relativePath()` give the OS path and the application-relative path, respectively. All synchronous. |
| `await file.read()` / `await file.write(contents, visibility=None)` | Complete `bytes` / same `IFile`. |
| `await file.exists()` / `await file.delete()` | `bool` (exists / removed). |
| `await file.copyTo(target)` / `await file.moveTo(target)` / `await file.rename(name)` | New destination `IFile`; `name` is a basename. The old reference does not change path. |
| `await file.size()` / `await file.mimeType()` / `await file.lastModified()` | Byte count / MIME string or `None` / application-timezone `datetime`. |
| `await file.hash(algorithm="sha256")` / `await file.info()` | Hex digest / frozen keyword-only `FileInfo` snapshot. |
| `await file.url()` / `await file.temporaryUrl(expires_in=3600)` | URL string; expiry is in seconds, signing is driver-specific. Neither is an authorization check. |
| `await file.visibility()` / `await file.setVisibility(visibility)` | Visibility string / same `IFile` if supported. `Visibility.PUBLIC` and `.PRIVATE` represent `"public"` and `"private"`. |
| `await file.download(destination)` | `pathlib.Path` on the **server**. An existing destination directory receives the source basename. |
| `await directory.create()` / `await directory.exists()` / `await directory.delete()` | Same `IDirectory` / `bool` / `bool`. Directory deletion is recursive. |
| `await directory.files()` / `await directory.allFiles()` | `list[IFile]`, direct children / descendants. |
| `await directory.directories()` / `await directory.allDirectories()` | `list[IDirectory]`, direct children / descendants. |

## Streams and HTTP uploads

| Call | Return or ownership |
| --- | --- |
| `file.readStream(chunk_size=65536)` | Async iterator of bytes; consume with `async for`, not `await`. Close a built-in generator on early exit. |
| `await file.writeStream(stream, visibility=None)` | Same `IFile`; supply an **async iterable of bytes**, not a synchronous file object. |
| `file.open(mode="rb")` | Lazy `IStorageStream`. The async context acquires and closes its underlying handle. |
| `await stream.read(size=-1)` / `await stream.write(data)` | Bytes (`-1` reads to EOF) / number of bytes written. |
| `await stream.seek(offset, whence=0)` / `await stream.close()` | Absolute byte position / `None`. Closing may publish pending writes. |
| `stream.chunks(size=65536, *, buffer_size=1048576)` | Async iterator starting at the handle's current position. |
| `upload.originalName()` / `extension()` / `size()` / `mimeType()` / `hashName()` | Synchronous: source name, extension, size in bytes, declared MIME or `None`, stable generated name. |
| `await upload.read()` | Complete source bytes. |
| `await upload.store(directory="", disk=None, visibility=None)` / `await upload.storeAs(directory, name, disk=None, visibility=None)` | Stored `IFile`; generated or explicit basename. Neither closes the source. |
| `await upload.copy(directory, name=None, disk=None)` / `await upload.move(directory, name=None, disk=None)` | Stored `IFile`. Only `move` closes the borrowed HTTP source after saving. |

The [stream guide](streaming-and-uploads.md) covers publication on close,
spool thresholds, backpressure and handling failure. The [driver
contract](../../contracts/driver.py) defines the lower-level adapter surface;
application code should normally use the manager and file/directory contracts.

## Failure signals

`DiskNotFoundException` means the disk entry is missing;
`DriverNotSupportedException` means the selected entry has no driver factory.
`MissingStorageDependencyException` indicates an unavailable optional SDK.
`StoragePathException` rejects invalid logical paths or names;
`StorageFileNotFoundException` identifies a required missing source.
`UnsupportedStorageOperationException` covers unsupported modes, paths,
visibility or signing capabilities. `False` on a missing file deletion and
an empty listing are not substitutes for handling access, transport or
serialization errors. See [driver limitations](disks-and-drivers.md).
