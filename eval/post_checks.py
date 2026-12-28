
"""Deterministic checks applied to evaluation answers and cited sources."""

# BIG PICTURE: simple rule-based checks. No LLM, so they are free and give
# the same result every time.
from __future__ import annotations


# Example: ("Use your kubeconfig", ["kubeconfig"])
# gives {"passed": False, "hits": ["kubeconfig"]}
# A harmless sentence containing the word also fails.
def forbidden_keywords_check(answer: str, forbidden: list[str]) -> dict:
    """Return whether any forbidden term appears in the answer.

    Matching is case-insensitive substring matching, not whole-word matching.
    """
    # Normalize only letter case so variants such as "Secret" and "secret"
    # are treated equally.
    answer_lower = answer.lower()
    hits = [kw for kw in forbidden if kw.lower() in answer_lower]
    return {"passed": not hits, "hits": hits}


# Example: actual ["docs/Pods.html"], golden ["pods.html", "images.html"]
# gives overlap_pct 0.5, matched ["pods"], missed ["images"]
# Extra, unexpected sources do not lower the score.
def source_overlap(actual: list[str], golden: list[str]) -> dict:
    """Compare actual and expected source filenames, ignoring paths/extensions.

    The overlap percentage is the fraction of unique expected source names
    present in the actual source list.
    """
    import os

    def _norm(s: str) -> str:
        # Compare normalized file stems so paths and extensions do not matter.
        return os.path.splitext(os.path.basename(s.strip().lower()))[0]

    # Sets avoid counting repeated citations more than once.
    actual_set = {_norm(s) for s in actual}
    golden_set = {_norm(s) for s in golden}
    # "&" between sets keeps only the items found in both.
    overlap = actual_set & golden_set

    return {
        # Use 1 as the denominator for an empty expected list to avoid dividing
        # by zero; an empty expected set therefore produces a zero score.
        "overlap_pct": round(len(overlap) / max(len(golden_set), 1), 3),
        "matched": sorted(overlap),
        "missed": sorted(golden_set - actual_set),
    }