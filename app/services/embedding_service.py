"""Create text embeddings, reusing cached vectors when available."""

from openai import OpenAI

from app.config import settings
from app.services.query_cache_service import query_cache


# Share one configured client for embedding requests.
openai_client = OpenAI(api_key=settings.openai_api_key)


def embed_texts(texts: list[str], model: str | None = None) -> list[list[float]]:
    """Return one embedding per input text, using the cache before the API.

    The returned vectors follow the same order as ``texts`` when the API
    provides an embedding for each cache miss.
    """
    # Avoid both cache lookups and an API request when there is no input.
    if not texts:
        return []

    # Use the configured embedding model unless the caller overrides it.
    if model is None:
        model = settings.embedding_model

    # Reserve each result's original position so cache hits and API results can
    # be combined without changing the order of the input texts.
    results: list[list[float] | None] = [None] * len(texts)

    # Keep cache misses separate so they can be embedded together in one request.
    miss_indices: list[int] = []
    miss_texts: list[str] = []

    for i, text in enumerate(texts):
        # A non-None cached vector fills this input's result slot immediately.
        cached = query_cache.get_embedding(text)
        if cached is not None:
            results[i] = cached

        else:
            # Remember the original index along with the text for later placement.
            miss_indices.append(i)
            miss_texts.append(text)

    # Skip the API call entirely when every input already had a cached vector.
    if miss_texts:
        # Batch only the uncached texts to reduce the number of API requests.
        response = openai_client.embeddings.create(input=miss_texts, model=model)

        # Match each returned vector to the corresponding miss, then cache it.
        for idx_in_misses, item in enumerate(response.data):
            original_idx = miss_indices[idx_in_misses]
            vector = item.embedding
            results[original_idx] = vector
            query_cache.set_embedding(miss_texts[idx_in_misses], vector)

    # Drop any unfilled slots and return vectors in their original input order.
    return [r for r in results if r is not None]
