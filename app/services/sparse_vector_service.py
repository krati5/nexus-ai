"""TF-IDF sparse retrieval and rank-based fusion helpers."""

import threading

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models import RetrievedChunk


class SparseVectorIndex:
    """Fit a TF-IDF index and return chunks ranked by cosine similarity."""

    def __init__(self) -> None:
        # Ignore common English stop words when building and querying the index.
        self.vectorizer = TfidfVectorizer(stop_words="english")
        # Keep each document's metadata aligned with its row in the TF-IDF matrix.
        self.documents: list[dict] = []
        self.matrix = None
        # Protect the fitted vectorizer, matrix, and documents as one state.
        self._lock = threading.RLock()


    def fit(self, documents: list[dict]) -> None:
        """Fit the vectorizer to document text and retain its sparse matrix."""
        # Fit the TF-IDF vectorizer to the provided documents and store the resulting matrix.
        # The documents should be a list of dictionaries, each containing at least a "text" field.
        # The lock ensures thread safety when updating the index because the index may be accessed concurrently in a multi-threaded environment. 
        # Examples include web servers handling multiple requests or background tasks that may update the index while it's being queried.
        
        with self._lock:
            # Keep metadata rows in the same order used to build the matrix.
            self.documents = documents
            if not documents:
                # An empty corpus has no vectors to search.
                self.matrix = None
                return

            # Treat a missing text field as empty text.
            texts = [doc.get("text", "") for doc in documents]
            try:
                # Learn the corpus vocabulary and vectorize each document.
                self.matrix = self.vectorizer.fit_transform(texts)
            except ValueError:
                # An all-empty or all-stop-word corpus can have no vocabulary.
                self.matrix = None
                return

            # An index with no features cannot match any query terms.
            # Features are the unique terms in the corpus that are used to create the TF-IDF vectors.
            # shape[1] is the number of columns (features) in the sparse matrix.
            # If the TF-IDF vectorizer learned no features, the matrix will have zero columns.
            if self.matrix.shape[1] == 0:
                self.matrix = None
        

    def search(self, query: str, top_k: int = 20) -> list[RetrievedChunk]:
        """Return up to ``top_k`` positive-similarity chunks for a query."""
        with self._lock:
            # An unfitted or empty index has no candidates to return.
            if self.matrix is None or len(self.documents) == 0:
                return []

            # Transform the query with the vocabulary learned during fit().
            query_vec = self.vectorizer.transform([query])

            # Compare the query with every document row and rank high to low.
            similarities = cosine_similarity(query_vec, self.matrix).flatten()
            top_indices = similarities.argsort()[::-1][:top_k]

            results: list[RetrievedChunk] = []
            for idx in top_indices:
                score = float(similarities[idx])
                # A zero score means there are no shared indexed terms.
                if score <= 0:
                    continue
                doc = self.documents[idx]

                # Return the original text/source with its sparse similarity.
                results.append(
                    RetrievedChunk(
                        text=doc.get("text", ""),
                        source=doc.get("source", ""),
                        score=score,
                    )
                )
            return results

def fuse_rrf(
    result_lists: list[list[RetrievedChunk]],
    rrf_k: int = 60,
) -> list[RetrievedChunk]:
    """Combine ranked lists with Reciprocal Rank Fusion (RRF).

    Each chunk contributes ``1 / (rrf_k + rank)``, with ranks starting at one.
    Chunk text is used as the identity key across lists.
    """
    scores: dict[str, float] = {}
    meta: dict[str, dict] = {}

    for result_list in result_lists:
        # Input order represents rank order: index zero is rank one.
        for rank, chunk in enumerate(result_list):
            # Add this list's rank contribution to the accumulated score.
            key = chunk.text
            scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank + 1)

            # Keep metadata from the first appearance of each text.
            if key not in meta:
                meta[key] = {"text": chunk.text, "source": chunk.source}

    # Sort by fused score descending and expose that score on each result.
    return [
        RetrievedChunk(text=text, source=meta[text]["source"], score=score)
        for text, score in sorted(scores.items(), key=lambda x: x[1], reverse=True)
    ]
    