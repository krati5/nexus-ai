"""Named retrieval/answer feature configurations used by the evaluation CLI."""

# BIG PICTURE: settings only, no logic. Each profile is one experiment.
# To compare fairly, pick two profiles that differ in as few flags as possible.
# Flags: search_mode = dense (meaning), sparse (words) or hybrid (both);
# enable_hyde = search using a drafted hypothetical answer;
# enable_rerank = re-order chunks with a second model;
# enable_crag = grade chunks and correct course if they are poor;
# enable_self_reflective = let the system critique and improve its answer;
# top_k = how many chunks to ask for.
from __future__ import annotations

# dict[str, dict]: keys are profile names, values are their flag dictionaries.
# Each profile name maps to flags passed to the evaluation invoker.
# `search_mode` chooses the retrieval strategy; the booleans enable optional
# retrieval/answer features; `top_k` is the requested number of result chunks.
# The invoker determines exactly how each setting is applied.
PROFILES: dict[str, dict] = {
    # Baseline: dense retrieval without the optional enhancement steps.
    "naive": {
        "search_mode": "dense",
        "enable_hyde": False,
        "enable_rerank": False,
        "enable_crag": False,
        "enable_self_reflective": False,
        "top_k": 5,
    },
    # Sparse-only retrieval control, useful for comparing lexical search with dense search.
    "sparse_only": {
        "search_mode": "sparse",
        "enable_hyde": False,
        "enable_rerank": False,
        "enable_crag": False,
        "enable_self_reflective": False,
        "top_k": 5,
    },
    # Hybrid retrieval without HyDE, reranking, CRAG, or self-reflection.
    "hybrid": {
        "search_mode": "hybrid",
        "enable_hyde": False,
        "enable_rerank": False,
        "enable_crag": False,
        "enable_self_reflective": False,
        "top_k": 5,
    },
    # Tests whether reranking improves the ordering of hybrid-retrieved chunks.
    "hybrid+rerank": {
        "search_mode": "hybrid",
        "enable_hyde": False,
        "enable_rerank": True,
        "enable_crag": False,
        "enable_self_reflective": False,
        "top_k": 5,
    },
    # Adds HyDE query expansion to hybrid retrieval and reranking.
    "hybrid+rerank+hyde": {
        "search_mode": "hybrid",
        "enable_hyde": True,
        "enable_rerank": True,
        "enable_crag": False,
        "enable_self_reflective": False,
        "top_k": 5,
    },
    # Adds CRAG retrieval-quality correction to hybrid retrieval and reranking.
    "hybrid+rerank+crag": {
        "search_mode": "hybrid",
        "enable_hyde": False,
        "enable_rerank": True,
        "enable_crag": True,
        "enable_self_reflective": False,
        "top_k": 5,
    },
    # Self-reflection appears only here, so its effect cannot be measured alone.
    # Enables every optional feature represented in this profile set.
    "all": {
        "search_mode": "hybrid",
        "enable_hyde": True,
        "enable_rerank": True,
        "enable_crag": True,
        "enable_self_reflective": True,
        "top_k": 5,
    },
}