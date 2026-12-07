# Storage manual

[Module overview](../README.md) · [Español](../es/README.md) · [Agent index](../llms.txt)

1. [Files and directories](files-and-directories.md): paths, metadata, copying and listings.
2. [Streams and uploads](streaming-and-uploads.md): chunk sizes, memory costs, handle ownership and publication.
3. [Disks and drivers](disks-and-drivers.md): settings, SDK dependencies, permissions and extension factories.
4. [API reference](api-reference.md): public entry points and their sync/async contracts.

Python 3.14+ is required. Memory and temporary-directory examples run
without cloud credentials or application bootstrap. Facade examples use
the application's `filesystems` configuration; cloud I/O additionally
requires the selected SDK, service configuration and permissions.
