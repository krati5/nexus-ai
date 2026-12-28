"""Aggregate evaluation metrics and print a concise terminal report."""

# BIG PICTURE: turns per-question results into averages and a printed table.
from __future__ import annotations

from statistics import mean

# The RAGAS metric columns included in the aggregate output.
METRIC_KEYS = [
    "faithfulness",
    "context_precision",
    "context_recall",
    "answer_relevancy",
]


def aggregate(rows: list[dict]) -> dict:
    """Average available per-row metrics and count forbidden-answer violations.

    Metrics with no non-None values are reported as None rather than as zero.
    """
    # Start empty, then add one average per metric.
    out: dict = {}
    for k in METRIC_KEYS:
        # r["..."] fails if the key is absent; r.get("...") returns None instead.
        # Ignore rows without metric output and metric values explicitly set to None.
        vals = [
            r["ragas_metrics"].get(k)
            for r in rows
            if r.get("ragas_metrics") and r["ragas_metrics"].get(k) is not None
        ]
        # Caution: a single NaN score makes this whole average NaN.
        # Round aggregate means for readable reports; preserve missing data as None.
        out[k] = round(mean(vals), 3) if vals else None
    # sum(1 for ... if ...) is a common way to count matching items.
    # Missing forbidden_check data defaults to passed, so only explicit failures
    # count as violations.
    out["forbidden_violations"] = sum(
        1 for r in rows if not r.get("forbidden_check", {}).get("passed", True)
    )
    # Example: {"faithfulness": 0.91, ..., "forbidden_violations": 0}
    return out


def print_table(payload: dict) -> None:
    """Print per-question metric results and an aggregate row as a Markdown table.

    Args:
        payload: Full evaluation payload containing profile, mode, rows,
            skipped questions, and aggregate metrics.
    """
    # Show run context and the number of skipped questions before the results.
    print(f"\n## Eval — profile={payload['profile']} mode={payload['mode']}")
    print(f"Skipped: {len(payload['skipped'])}")
    print()
    # Keep column order and labels consistent for easy terminal comparisons.
    print(
        "| id | feature | faith | ctx_prec | ctx_recall | ans_rel | forbidden |"
    )
    print(
        "|----|---------|-------|----------|------------|---------|-----------|"
    )

    # f"..." strings insert values inside {}. ":.2f" means two decimal places.
    for r in payload["rows"]:
        # Caution: a missing score prints as 0.00, and a score stored as None
        # would raise an error in the formatting below.
        # A missing metrics mapping is rendered with zero defaults in the table.
        m = r.get("ragas_metrics") or {}
        fb = (
            "OK"
            if r["forbidden_check"]["passed"]
            else f"FAIL: {r['forbidden_check']['hits']}"
        )
        print(
            f"| {r['id']} | {r['demonstrates_feature']} | "
            f"{m.get('faithfulness', 0):.2f} | "
            f"{m.get('context_precision', 0):.2f} | "
            f"{m.get('context_recall', 0):.2f} | "
            f"{m.get('answer_relevancy', 0):.2f} | {fb} |"
        )

    # There is no aggregate row to display when every question was skipped.
    if not payload["rows"]:
        print("(no rows evaluated — all goldens skipped)")
        return

    a = payload["aggregate"]

    # Append the precomputed means and total forbidden-keyword violation count.
    print(
        f"| **AGG** | — | **{a['faithfulness']}** | "
        f"**{a['context_precision']}** | **{a['context_recall']}** | "
        f"**{a['answer_relevancy']}** | "
        f"violations={a['forbidden_violations']} |"
    )