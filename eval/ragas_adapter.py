"""Adapt evaluation rows and application settings to the RAGAS evaluation API."""

from __future__ import annotations

import os

from datasets import Dataset
from langchain_openai import OpenAIEmbeddings
from ragas import evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import llm_factory
from ragas.metrics import (
    answer_relevancy,
    context_precision,
    context_recall,
    faithfulness,
)


from app.config import settings


# Metrics to compute for every successful evaluation row.
# Faithfulness checks grounding in retrieved context; context_precision checks
# ranking quality; context_recall checks coverage of the reference; and
# answer_relevancy checks whether the response addresses the user's question.
METRICS = [
    faithfulness,
    context_precision,
    context_recall,
    answer_relevancy,
]



def _get_ragas_llm():
    """Create the LLM used by RAGAS for its LLM-judged metrics."""
    # Provide the configured API key only when the process has no key already.
    # setdefault preserves an environment-specific key if one was supplied.
    os.environ.setdefault("OPENAI_API_KEY", settings.openai_api_key)
    # Use the configured grader model rather than the answer-generation model.
    return llm_factory(settings.llm_model_grader)


def _get_ragas_embeddings():
    """Create an embeddings adapter using the application's model and API key."""
    lc_emb = OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
    )
    # RAGAS expects its own embeddings interface; this wrapper adapts LangChain's.
    return LangchainEmbeddingsWrapper(lc_emb)


def build_dataset(rows: list[dict]) -> Dataset:
    """Convert runner result rows into the column names expected by RAGAS.

    Every input row must contain question, answer, contexts, and ground_truth.
    """
    # Hugging Face Dataset.from_dict expects column-oriented lists. Each list
    # below is built in input order so the fields for one question stay aligned.
    return Dataset.from_dict(
        {
            "user_input": [r["question"] for r in rows],
            "response": [r["answer"] for r in rows],
            "retrieved_contexts": [r["contexts"] for r in rows],
            "reference": [r["ground_truth"] for r in rows],
        }
    )


def run(rows: list[dict]) -> list[dict]:
    """Evaluate successful answer rows and return one metric dictionary per row."""
    # RAGAS cannot evaluate an empty dataset; let callers handle the no-results case.
    if not rows:
        return []

    # Build the dataset, evaluate all configured metrics, and supply the
    # application's grader model and embedding configuration.
    ds = build_dataset(rows)
    result = evaluate(
        ds,
        metrics=METRICS,
        llm=_get_ragas_llm(),
        embeddings=_get_ragas_embeddings(),
        show_progress=False,
    )
    # Convert the RAGAS result table into ordinary dictionaries for JSON reports.
    return result.to_pandas().to_dict(orient="records")



