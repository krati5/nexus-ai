# Understanding `app/services/vector_store.py`

[`app/services/vector_store.py`](../../app/services/vector_store.py) stores text chunks and their embeddings in Qdrant, then supports dense, sparse, and hybrid retrieval.

## Configuration and vector size

The module reads the Qdrant URL and collection name from `app.config.settings`. `VECTOR_SIZE` is fixed at `1536`; the embeddings written to this collection must have that dimension.

`get_client()` creates a `QdrantClient` for the configured URL with a 30-second timeout. The functions call this helper when they need to access Qdrant.

## Collection setup

`ensure_collection()` lists the existing collection names. If the configured collection is absent, it creates one with:

- Vector size `1536`.
- Cosine distance for dense-vector comparisons.

If the collection already exists, this function leaves it as-is; it does not verify or change its vector size or distance configuration.

## Writing chunks: `upsert_chunks(chunks, embeddings)`

This function:

1. Ensures the destination collection exists.
2. Pairs each chunk with its embedding using `zip(..., strict=True)`.
3. Creates a Qdrant point with a generated UUID, the vector, and a payload containing the chunk's `text` and `source`.
4. Sends the points to Qdrant with `upsert()`.

The strict zip raises `ValueError` if the number of chunks differs from the number of embeddings. Since each call generates new UUIDs, repeated calls create new point IDs rather than reusing an existing ID for the same chunk.

## Dense retrieval: `search(query_embedding, top_k=5)`

This function calls Qdrant's `query_points()` with the query vector, a result limit of `top_k`, and payload retrieval enabled. It converts each returned point into a `RetrievedChunk` containing:

- `text` and `source` from the point payload (empty strings are used if those keys are absent).
- `score` converted to a Python `float`.

`search()` expects the collection to exist already; it does not call `ensure_collection()`.

## Sparse retrieval

`_build_sparse_index()` imports `SparseVectorIndex` locally, reads up to 10,000 points from the collection with payloads but without dense vectors, and builds document records from their text, source, and point ID. It fits a new sparse index from those records each time it is called. The scroll continuation token is not used, so collections larger than 10,000 points are not fully loaded here.

`sparse_search(query_text, top_k=5)` builds that index and returns the sparse search results. The function's docstring describes this as TF-IDF search; the sparse index implementation is provided by `app.services.sparse_vector_service`.

## Hybrid retrieval

`hybrid_search(query_embedding, query_text, top_k=5, rrf_k=60, sparse_top_k=20)`:

1. Gets up to `sparse_top_k` dense results.
2. Builds the sparse index and gets up to `sparse_top_k` sparse results.
3. Combines the two ranked lists with `fuse_rrf()`, using `rrf_k` as its rank-fusion parameter.
4. Returns at most `top_k` fused results.

The wider candidate count gives rank fusion more results than the final number returned. The `fuse_rrf()` helper receives both result lists and `rrf_k` and produces the fused list.

## Dependencies and errors

This module expects `app.models.RetrievedChunk` for its result objects and imports `SparseVectorIndex` and `fuse_rrf` from `app.services.sparse_vector_service` when sparse or hybrid retrieval is requested. It does not catch Qdrant or sparse-index errors, so they propagate to the caller.
