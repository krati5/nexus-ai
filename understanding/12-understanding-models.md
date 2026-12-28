# Understanding `app/models.py`

[`app/models.py`](../app/models.py) defines Pydantic models for incoming requests, outgoing responses, retrieved chunks, and evaluation results. These models provide shared data shapes and validate values when Pydantic constructs an instance.

## Request models

### `ChatRequest`

Represents a chat message submitted to the assistant.

- `message` is required and has a length limit of 1–2000 characters.
- Its validator trims leading/trailing whitespace and rejects blank content.
- The validator also rejects content matching the application's configured screening patterns and content consisting only of punctuation or symbols.

The screening is a lightweight input check, not a replacement for safe prompt handling or other application safeguards.

### `QueryRequest`

Represents a retrieval/query request.

| Field | Default / constraint | Purpose |
|---|---|---|
| `question` | Required; 1–2000 characters | Text to search for and answer. |
| `enable_rerank` | `False` | Whether to request reranking. |
| `top_k` | `5`, from 1 through 50 | Number of final results requested. |
| `enable_hyde` | `False` | Whether to enable hypothetical-document expansion. |
| `search_mode` | `"dense"` | Search strategy: `"dense"`, `"sparse"`, or `"hybrid"`. |
| `enable_crag` | `True` | Whether to enable CRAG evaluation. |
| `enable_self_reflective` | `False` | Whether to enable reflective answer processing. |

The question validator trims whitespace, rejects blank or punctuation-only input, and applies the same category of screening used for chat messages.

## Response models

### `ChatResponse`

Represents the structured response returned by chat processing.

- `answer` is required; the model allows an empty string.
- `sources` defaults to an empty list.
- `confidence` is required and must be between 0 and 1, inclusive.
- `pending_sql` is optional and contains a `PendingSQLBlock` when present.
- `cache_hit` defaults to `False`.
- `cost_saved` defaults to `"$0.00"`.
- `metadata` defaults to a new `ResponseMetadata` instance.

### `PendingSQLBlock`

Carries a pending SQL statement and its `query_id`. `explanation` is optional and defaults to an empty string.

### `ResponseMetadata`

Carries optional response details:

- `route` defaults to `"rag"`.
- `retrieved_chunks` defaults to an empty list of `RetrievedChunkPreview` entries.
- `cache_hit` and `reflection_iterations` default to `False` and `0`.
- `reflection_score` and `refined_question` may be `None` when unavailable.

The list uses `Field(default_factory=list)` so each model instance gets its own list.

### `RetrievedChunkPreview`

Describes a chunk included in response metadata. It has `text` and `source` fields, plus a `score` that defaults to `0.0`.

## Retrieval and evaluation models

### `RetrievedChunk`

Represents a chunk used by retrieval code. It contains `text` and `source`, with a `score` defaulting to `0.0`.

### `CRAGEvaluation`

Stores a relevance score, label, confidence, and reasoning. Its fields default to `0.0` or an empty string; this model does not add numeric range constraints.

### `ReflectionResult`

Stores the result of self-RAG reflection:

- `reflection_score` defaults to `0.0`.
- `needs_regeneration` defaults to `False`.
- `refined_question` and `reasoning` default to empty strings.

## How validation works

`BaseModel` supplies Pydantic's model parsing and field validation. `Field(...)` marks a required value, while `Field(default_factory=...)` creates a fresh mutable default for each model instance. The two `field_validator` methods normalize and screen the request text before returning it.

These models define data contracts; they do not call the LLM, perform retrieval, or execute pending SQL themselves.
