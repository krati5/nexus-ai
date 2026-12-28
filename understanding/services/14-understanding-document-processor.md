# Understanding `app/services/document_processor.py`

[`app/services/document_processor.py`](../../app/services/document_processor.py) uses Docling to convert a file into a document, split it into chunks, and return the chunk text with source metadata.

## `DocumentProcessor`

The class creates and keeps two Docling objects:

- A `DocumentConverter` for parsing input documents. Its PDF format options use a `PdfPipelineOptions` configuration.
- A `HybridChunker` for turning the parsed document into smaller content chunks.

The PDF pipeline explicitly requests the `MPS` accelerator and eight threads. This is a fixed setting in the current implementation; the class does not select a different accelerator or provide a fallback.

## `process_document(file_path)`

This method:

1. Converts the file at `file_path` with Docling.
2. Gets the parsed document from the conversion result.
3. Passes that document to the chunker.
4. Creates one dictionary for each chunk.
5. Logs the number of generated chunks and returns the list.

Each result always has:

| Key | Value |
|---|---|
| `text` | The chunk's text. |
| `source` | The input path's basename, without its directory. |

If the chunk has metadata containing document items and page provenance, the method also adds `page_number`. It takes the page number from the first provenance entry of the first document item. Chunks without that metadata still return with `text` and `source`.

Example shape:

```python
[
    {
        "text": "Text from one chunk...",
        "source": "manual.pdf",
        "page_number": 1,
    }
]
```

The actual `page_number` is determined by Docling's provenance data. It is not added when that data is unavailable.

## Errors and output

The method returns chunks in memory; it does not save them to a file or database. Conversion, chunking, and logging errors are not caught here, so exceptions propagate to the caller.

The accelerator is set to `MPS` explicitly. Verify that this setting is supported by the runtime environment before using the processor on a different platform or accelerator.
