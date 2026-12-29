# Understanding `app/services/sparse_vector_service.py`

[`app/services/sparse_vector_service.py`](../../app/services/sparse_vector_service.py) implements lexical retrieval with TF-IDF and combines ranked retrieval lists using Reciprocal Rank Fusion (RRF).

## Sparse search with TF-IDF

`SparseVectorIndex` represents each document using weighted word features:

1. `fit(documents)` reads each record's `text` and fits a `TfidfVectorizer`, excluding common English stop words.
2. The vectorizer learns a vocabulary from the corpus and creates a sparse TF-IDF matrix. Each matrix row stays aligned with its original document metadata.
3. `search(query, top_k)` transforms the query using the fitted vocabulary.
4. It computes cosine similarity between the query vector and each document row.
5. It ranks rows by similarity, takes up to `top_k`, and omits results whose score is zero or lower.
6. It returns matching text and source in `RetrievedChunk` objects. For sparse-only search, each score is the TF-IDF cosine similarity.

Sparse retrieval is **lexical**: it is most useful when query and document text share meaningful terms. It does not create embeddings or infer semantic similarity between unrelated wording.

An empty document list, or a corpus that produces no usable vocabulary (for example, empty text or only stop words), leaves the index without a searchable matrix. In that case, search returns an empty list. A lock protects the index state while it is fitted and queried.

## Dense search versus sparse search

The application's dense and sparse retrievers use different representations:

| Retriever | Input representation | Matching signal |
|---|---|---|
| Dense | A numeric embedding for the query and each stored chunk | Similarity between embedding vectors; Qdrant is configured for cosine distance. This can match semantically related wording. |
| Sparse | TF-IDF word-feature vectors built from chunk text | Cosine similarity over weighted terms; this favors shared vocabulary. |

They complement each other: dense search can find related concepts despite wording differences, while sparse search can strongly match exact or distinctive terms.

## Hybrid search flow

`hybrid_search()` in [`vector_store.py`](../../app/services/vector_store.py) runs the two searches independently:

1. It queries Qdrant with the dense query embedding and collects a candidate ranking.
2. It builds a TF-IDF index from stored chunk text and collects a sparse ranking for the original query text.
3. It passes both ordered result lists to `fuse_rrf()`.
4. It returns the first `top_k` results from the fused ranking.

The searches may each return up to `sparse_top_k` candidates, which can be larger than the final `top_k`. This gives the fusion step a broader candidate pool.

## Reciprocal Rank Fusion (RRF)

Dense similarity scores and sparse TF-IDF scores are on different scales, so hybrid search combines **rank positions** instead of adding the raw scores.

For a document \(d\), RRF calculates:

```text
RRF_score(d) = sum over rankings r of 1 / (rrf_k + rank_r(d))
```

Ranks start at 1. With the default `rrf_k=60`, a document in rank 1 of one list receives `1 / 61` from that list. A document found in both lists receives a contribution from each; appearing near the top in multiple rankings therefore increases its fused score.

`fuse_rrf()` sorts results by this summed score, descending. The returned `RetrievedChunk.score` is the **RRF score**, not the original dense similarity or sparse cosine similarity. Increasing `rrf_k` reduces the difference between contributions from different rank positions.

### Identity and metadata behavior

The fusion helper uses chunk `text` as the identity key. If the same text appears in both result lists, its scores are combined. If two distinct chunks have identical text, they are also treated as one result. The `source` is kept from the first occurrence of that text in the input rankings.

## How the methods connect

- `SparseVectorIndex.fit()` and `.search()` provide the sparse ranking.
- `vector_store.sparse_search()` builds the sparse index and returns only its ranking.
- `vector_store.search()` supplies the dense Qdrant ranking.
- `vector_store.hybrid_search()` combines the dense and sparse rankings through `fuse_rrf()`.

The vector-store helper rebuilds the sparse index from the stored collection for each sparse or hybrid search; this module does not persist a separate sparse index.
