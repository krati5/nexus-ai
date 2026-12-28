# Understanding `app/services/rag_service.py`

[`app/services/rag_service.py`](../../app/services/rag_service.py) coordinates the application's retrieval and answer-generation steps. It routes requests, applies retrieval options, creates responses, and caches the response produced by the selected route.

## Main entry points

### `run_rag(question, flags=None)`

This is the answer-returning entry point. Its flow is:

1. Build a cache context from the supported flags and look for a cached answer.
2. If a cached answer exists, validate it as `ChatResponse`, mark the response and its metadata as cache hits, and return it.
3. Otherwise, classify the question's intent.
4. Route `sql` to `_run_sql_inline()`, `hybrid` to `_run_hybrid_inline()`, and other intents through retrieval and answer generation.
5. Cache the serialized response and return it.

Only a dictionary is treated as a set of flags. `None` and other values use the default options.

### `run_rag_with_trace(question, flags=None)`

This entry point follows the intent-specific paths without reading or writing the RAG-answer cache. It returns a pair:

```text
(ChatResponse, retrieved_chunks)
```

For SQL intent, SQL result previews are converted to `RetrievedChunk` objects. For hybrid intent, the hybrid helper already returns both values. The name `run_rag_with_trace_no_cache` is an alias for this function.

## Retrieval: `_retrieve()`

The function reads `top_k`, `search_mode`, `enable_rerank`, `enable_hyde`, and `enable_crag` from the flags, using defaults when they are absent.

### Retrieval selection

When reranking is enabled, it first requests `settings.reranker_initial_top_k` candidates. Otherwise it requests `top_k` directly.

The retrieval branch order is:

1. If `enable_hyde` is true, use `HyDERetriever`.
2. Otherwise, if `search_mode` is `"sparse"`, use sparse search.
3. If it is `"hybrid"`, create a query embedding and use hybrid search.
4. Otherwise, create a query embedding and use dense search.

This means HyDE takes precedence over the selected search mode, and an unrecognized mode falls through to dense search.

### Reranking and CRAG

If reranking is enabled and there are candidates, `Reranker` reduces them to `top_k`. Without reranking, the list is sliced to `top_k`.

The resulting chunks are passed to `crag_pipeline()` together with the `enable_crag` setting. The helper returns the chunks plus an evaluation and a `used_web` indicator. This function logs the evaluation details and returns the chunks.

## Answer generation: `_generate()`

This function:

1. Formats retrieved chunks with `build_spotlighted_context()` and creates the system prompt.
2. Generates an initial answer using the configured LLM service.
3. If `enable_self_reflective` is true, asks the reflection helpers to assess the answer. When `should_regenerate()` requests another attempt, it uses the refined question if available and generates again.
4. Builds chunk previews and returns a `ChatResponse`.

The RAG response uses a fixed confidence value of `0.7`. Its metadata includes the route, retrieved chunk previews, the number of regenerated answers, the last reflection score, and the last refined question when one was used. When self-reflection is disabled, the iteration count is `0` and the score and refined question are `None`.

The `sources` list is built from a set of chunk source names, so duplicate names are removed but their order is not guaranteed.

## SQL route: `_run_sql_inline()`

This helper asks `SQLService` to generate and execute a query. If it returns rows, they are formatted as JSON text and represented as retrieved-chunk previews with source `"query_results"`. An empty result set produces `"No results."` and no row previews.

Successful SQL responses use route `"sql"` and confidence `0.9`. If query generation or execution raises an exception, the helper logs it and returns an error-text response with confidence `0.0` instead of re-raising the exception.

## Hybrid route: `_run_hybrid_inline()`

The hybrid helper retrieves document chunks and separately asks `SQLService` for database results. It builds one LLM prompt from the document context and, when rows exist, a JSON-formatted database-results section.

If the SQL leg raises an exception, it logs a warning and continues with the document context. The returned response uses route `"hybrid"` and confidence `0.8`, and the function also returns the retrieved document chunks for callers that need a trace.

## Cache context: `_cache_context()`

The cache context includes the options that can change retrieval or answer generation:

- Search mode.
- HyDE, reranking, CRAG, and self-reflection switches.
- `top_k`.

`run_rag()` passes both the question and this context to the cache, then stores the response using `response.model_dump()`. On a cache hit, it marks both `ChatResponse.cache_hit` and `ResponseMetadata.cache_hit`.

## Supporting helpers

`_flag()` reads an option only when `flags` is a dictionary; otherwise it returns the supplied default. The other helpers delegate work to focused modules for embeddings, vector search, SQL, reranking, CRAG, reflection, prompt construction, and caching.
