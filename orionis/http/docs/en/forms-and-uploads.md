# Forms and uploaded files

Call `await request.form()` for `multipart/form-data` with a boundary in `Content-Type`. It reads parts incrementally and returns a `FormData`. For `application/x-www-form-urlencoded`, use `formUrlEncoded()` to take the last value for each name or `data()` to preserve repeated names as lists.

| Accessor | Result |
|---|---|
| `get(name, default)`, `form[name]` | Last value for a name. Use `get()` to supply a default. |
| `getAll(name)` | All text and file values for a name, in submission order. |
| `fields`, `files` | Dictionaries grouping text values or `UploadedFile` objects into lists by field name. |
| `allItems`, `multiItems()` | Ordered sequence of every name-value pair, including repeats. |

## Inspecting an attachment

```python
from orionis.http import Request, response


async def inspect_attachment(request: Request):
    form = await request.form()
    with form:
        uploads = form.files.get("attachment", [])
        if len(uploads) != 1:
            return response.json({"message": "One attachment is required"}, 422)

        upload = uploads[0]
        return response.json(
            {
                "filename": upload.filename,
                "size": upload.size,
                "extension": upload.extension,
                "labels": form.fields.get("label", []),
            }
        )
```

This handler returns metadata and labels after checking that exactly one file was submitted as `attachment`. Use a synchronous `with` block or call `form.close()` explicitly when all the uploads can be released before the handler returns. The kernel closes the request's uploads when response handling finishes, including attached background work. If a response stream or an attached task needs the upload, leave the form open until the kernel closes it. Persist a copy during the request when a detached job needs it after cleanup.

## Reading and saving files

`UploadedFile.filename` is a sanitized name. `content_type` comes from the submitted header, while `extension` is the lowercase suffix of the sanitized name, including its dot. Check `size` and validate the bytes for the intended use. Generate your own storage name and resolve it to a destination the application controls and is authorized to write. [Storage](../../../storage/docs/en/README.md)

`read()` loads the full file from its beginning and `chunks(size)` reads it incrementally from the beginning. `save(path)` copies it in chunks and overwrites a destination file if present. The parent directory must already exist. These methods are synchronous, so offload large copies if they would block the event loop. `replace(data)` replaces the upload bytes and updates `size`. Closing the upload releases its backing temporary file.

## Multipart limits

Files start in memory and spill to temporary storage above the upload memory threshold. The parser tracks retained field and in-memory file bytes separately from the total bytes received. The memory counters cover payload bytes and do not measure process memory. Truncated or invalid input can fail parsing, and the parser closes partial uploads on failure.

| Setting in `config/http.py` | Initial value |
|---|---:|
| `HTTP_MAX_FILES` | 32 files |
| `HTTP_MAX_FIELDS` | 128 text fields |
| `HTTP_MAX_PART_SIZE` | 10 MiB per part |
| `HTTP_MAX_FIELD_SIZE` | 1 MiB per text field |
| `HTTP_MAX_PART_HEADER_SIZE` | 16 KiB per part's headers |
| `HTTP_UPLOAD_MEMORY_THRESHOLD` | 256 KiB per file before spilling |
| `HTTP_MAX_MULTIPART_MEMORY_SIZE` | 8 MiB retained across fields and in-memory uploads |

Zero for `HTTP_MAX_FILES` or `HTTP_MAX_FIELDS` disallows that part kind. The overall request body limit still applies, including multipart boundaries and headers. Plan for disk and memory use across concurrent requests. See [request limits](requests-and-validation.md#reading-input-once-and-setting-limits) and [configuration](../../../../config/http.py).

See the [HTTP API reference](api-reference.md), [FormData](../../payload/form_data.py), [UploadedFile](../../payload/uploaded_file.py) and the [multipart parser](../../payload/stream_parser.py). Tests cover [uploads](../../../../tests/http/payload/test_uploaded_file.py), [incremental parsing](../../../../tests/http/payload/test_stream_parser.py) and [limits](../../../../tests/http/payload/test_body_limits.py).
