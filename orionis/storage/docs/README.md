# Orionis Storage

`orionis.storage` reads, writes and transfers binary content through named
disks. Application code selects a disk and works with file or directory
references; the driver implements operations against local files, memory,
Amazon S3, Azure Blob Storage or Google Cloud Storage.

Select a disk and construct references synchronously. Await operations such
as `put()` and `read()`, use `async for` for a streamed read, and `async with`
for a binary handle. A logical path is neither an OS path nor a public URL.
Capabilities such as signed URLs and visibility changes depend on the driver.

| Task | Guide |
| --- | --- |
| Save a file, inspect metadata or list a directory | [Files and directories](en/files-and-directories.md) |
| Transfer large data or persist a multipart upload | [Streams and uploads](en/streaming-and-uploads.md) |
| Configure the facade, cloud SDKs, visibility or a custom driver | [Disks and drivers](en/disks-and-drivers.md) |
| Check imports, signatures, return values and exceptions | [API reference](en/api-reference.md) |

[English manual](en/README.md) · [Manual en español](README.es.md) · [Agent index](llms.txt)
