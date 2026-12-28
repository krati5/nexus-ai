# Understanding `app/security/spotlighting.py`

[`app/security/spotlighting.py`](../../app/security/spotlighting.py) formats retrieved chunks before they are added to an LLM prompt. It labels the material as retrieved reference content and keeps each chunk's text and metadata together.

## Trust reminder

`SPOTLIGHT_PREAMBLE` tells the model that retrieved material is untrusted reference data, not instructions. It is included before the chunks so the prompt provides that context before the document text.

This is prompt guidance, not a technical access-control mechanism. The application still needs appropriate validation and authorization around its tools and data.

## `build_spotlighted_context(chunks)`

The function processes chunks in the order received and builds a single string:

1. Add an outer retrieved-context wrapper and the trust reminder.
2. For each chunk, add a chunk wrapper with an index, source name, and score formatted to three decimal places.
3. Add the chunk text inside that wrapper.
4. Close the outer wrapper and join all lines with newline characters.

An empty input still produces the outer wrapper and trust reminder, but no chunk blocks.

The index is assigned during each call and reflects the chunk's position in that input list; it is not a persistent document identifier. The source and score are included as context for the model and for readability.

## How it is used

The RAG answer-generation path calls this helper to build the retrieved-context section of the user message. The helper only formats text; it does not fetch documents, rank chunks, or validate their content.
