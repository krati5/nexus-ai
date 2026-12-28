"""Qdrant-backed storage and dense, sparse, and hybrid search helpers."""

from __future__ import annotations

import uuid

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.config import settings
from app.models import RetrievedChunk


# Dense vectors stored by this service must match this collection dimension.
VECTOR_SIZE = 1536


def get_client() -> QdrantClient:
    """Create a Qdrant client using the configured URL and request timeout."""
    return QdrantClient(url=settings.qdrant_url, timeout=30)


def ensure_collection() -> None:
    """Create the configured collection if it does not already exist."""
    client = get_client()
    existing = {c.name for c in client.get_collections().collections}

    if settings.qdrant_collection not in existing:
        # New collections use fixed-size vectors and cosine-distance search.
        client.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )


def upsert_chunks(chunks: list[RetrievedChunk], embeddings: list[list[float]]) -> None:
    """Store chunk text, source, and matching vectors as Qdrant points.

    ``zip(strict=True)`` raises ``ValueError`` if the chunk and embedding lists
    do not have the same number of entries.
    """
    # Ensure the destination exists before writing points.
    ensure_collection()
    client = get_client()

    # A new UUID gives each inserted chunk its own Qdrant point identifier.
    # The payload keeps the original text and source alongside its vector.
    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=embedding,
            payload={"text": chunk.text, "source": chunk.source},
        )
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    ]

    # Upsert sends the complete batch of points to the configured collection.
    client.upsert(collection_name=settings.qdrant_collection, points=points)


def search(query_embedding: list[float], top_k: int = 5) -> list[RetrievedChunk]:
    """Return the top matching chunks for a dense query vector."""
    client = get_client()

    # Request the stored payload so each result can include text and source.
    results = client.query_points(
        collection_name=settings.qdrant_collection,
        query=query_embedding,
        limit=top_k,
        with_payload=True,
    ).points

    # Adapt Qdrant's scored points to the application's RetrievedChunk model.
    return [
        RetrievedChunk(
            text=p.payload.get("text", ""),
            source=p.payload.get("source", ""),
            score=float(p.score),
        )
        for p in results
    ]


def _build_sparse_index():
    """Build a sparse-search index from up to 10,000 stored points.

    The sparse implementation is imported here so dense-only operations do not
    import it.
    """
    from app.services.sparse_vector_service import SparseVectorIndex

    client = get_client()

    # This reads one page of point data; the returned continuation token is unused.
    all_points, _next_page = client.scroll(
        collection_name=settings.qdrant_collection,
        limit=10000,
        with_payload=True,
        with_vectors=False,
    )

    # Sparse search needs text, source, and an identifier, not dense vectors.
    documents = [
        {
            "text": point.payload.get("text", "") if point.payload else "",
            "source": point.payload.get("source", "") if point.payload else "",
            "id": str(point.id),
        }
        for point in all_points
    ]
    sparse_index = SparseVectorIndex()
    # Fit the index from the current collection contents for this search.
    sparse_index.fit(documents)
    return sparse_index


def sparse_search(query_text: str, top_k: int = 5) -> list[RetrievedChunk]:
    """Pure sparse search using TF-IDF (no dense embeddings, no fusion)."""
    # Rebuild the sparse index, then return its top-ranked chunks.
    sparse_index = _build_sparse_index()
    return sparse_index.search(query_text, top_k=top_k)


def hybrid_search(
    query_embedding: list[float],
    query_text: str,
    top_k: int = 5,
    rrf_k: int = 60,
    sparse_top_k: int = 20,
) -> list[RetrievedChunk]:
    """Fuse dense and sparse rankings, then return the requested top results.

    ``sparse_top_k`` controls the candidate count fetched from both search
    methods; ``top_k`` limits the final fused list.
    """
    from app.services.sparse_vector_service import fuse_rrf

    # Fetch a wider candidate set from each retriever before rank fusion.
    dense_results = search(query_embedding, top_k=sparse_top_k)
    sparse_index = _build_sparse_index()
    sparse_results = sparse_index.search(query_text, top_k=sparse_top_k)

    # Delegate rank fusion to the helper, passing both result lists and rrf_k.
    fused = fuse_rrf([dense_results, sparse_results], rrf_k=rrf_k)
    return fused[:top_k]
