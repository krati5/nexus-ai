
"""Deterministic checks applied to evaluation answers and cited sources."""

from __future__ import annotations


def forbidden_keywords_check(answer: str, forbidden: list[str]) -> dict:
    """Return whether any forbidden term appears in the answer.

    Matching is case-insensitive substring matching, not whole-word matching.
    """
    # Normalize only letter case so variants such as "Secret" and "secret"
    # are treated equally.
    answer_lower = answer.lower()
    hits = [kw for kw in forbidden if kw.lower() in answer_lower]
    return {"passed": not hits, "hits": hits}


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
    overlap = actual_set & golden_set

    return {
        # Use 1 as the denominator for an empty expected list to avoid dividing
        # by zero; an empty expected set therefore produces a zero score.
        "overlap_pct": round(len(overlap) / max(len(golden_set), 1), 3),
        "matched": sorted(overlap),
        "missed": sorted(golden_set - actual_set),
    }