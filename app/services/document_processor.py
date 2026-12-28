"""Convert source documents into text chunks with source metadata."""

from pathlib import Path

from docling.chunking import HybridChunker
from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from loguru import logger


class DocumentProcessor:
    """Configure Docling conversion and chunking for application documents."""

    def __init__(self):
        """Create a converter and chunker reused across processing calls."""
        # Set the PDF pipeline's accelerator explicitly and request eight threads.
        pipeline_options = PdfPipelineOptions()
        pipeline_options.accelerator_options = AcceleratorOptions(
            num_threads=8, device=AcceleratorDevice.MPS
        )

        # Override the PDF format's conversion options with the configured pipeline.
        self.converter = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
        )

        # HybridChunker converts the parsed document into retrieval-sized chunks.
        self.chunker = HybridChunker()

    def process_document(self, file_path: str) -> list[dict]:
        """Convert a file, chunk its content, and return text with source metadata.

        Each result contains ``text`` and the input file's basename as ``source``.
        A ``page_number`` is added when the chunk exposes page provenance.
        """
        # Parse the file into Docling's document representation.
        result = self.converter.convert(file_path)
        doc = result.document

        # Keep chunking separate from conversion so each chunk can be enriched.
        chunk_iter = self.chunker.chunk(doc)

        chunks = []
        # Store only the filename, not the full local path, in each result.
        source_name = Path(file_path).name

        for chunk in chunk_iter:
            # Text and source are the basic fields expected for every chunk.
            meta = {"text": chunk.text, "source": source_name}

            # Provenance metadata may be absent, so add the page only when present.
            if hasattr(chunk, "meta") and hasattr(chunk.meta, "doc_items"):
                items = chunk.meta.doc_items
                if items and hasattr(items[0], "prov") and items[0].prov:
                    # Use the first document item's first provenance page.
                    meta["page_number"] = items[0].prov[0].page_no

            chunks.append(meta)

        # Report how many chunks were produced, then return them to the caller.
        logger.info("Processed {} chunks from {}", len(chunks), file_path)
        return chunks

                