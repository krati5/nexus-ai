"""Command-line runner for the Ragas evaluation harness."""

# BIG PICTURE: this is the file you run. Order of work:
# options -> load questions -> ask the app -> score -> check -> save -> print.
# Run from the project root:  python -m eval.run_ragas --profile naive
# "from __future__ import annotations" (next line) lets type hints be written
# freely; Python stores them as text instead of evaluating them immediately.
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path

# Our own modules. The "eval." prefix is why you must run from the project root.
from eval.invokers import ServiceInvoker, SkippedIntent
from eval.post_checks import forbidden_keywords_check, source_overlap
from eval.profiles import PROFILES
from eval.ragas_adapter import run as run_ragas
from eval.reporting import aggregate, print_table
from eval.schema import load_goldens


# "-> None" is a type hint: this function returns nothing.
def main() -> None:
    """Parse options, run selected questions, and write an evaluation report."""
    # argparse reads options typed after the command, builds --help text,
    # and rejects values that are not listed in "choices".
    # Define the command-line options that control which questions and system
    # configuration are evaluated.
    ap = argparse.ArgumentParser(description="Run Ragas eval harness")
    ap.add_argument(
        "--profile",
        required=True,
        choices=list(PROFILES.keys()),
        help="Flag profile to evaluate",
    )
    ap.add_argument(
        "--questions",
        default="eval/seed_questions.yaml",
        help="Path to seed questions YAML",
    )
    ap.add_argument(
        "--filter",
        default=None,
        help="Only run goldens with demonstrates_feature == FILTER (plus baseline)",
    )
    ap.add_argument(
        "--mode",
        default="service",
        choices=["service", "api"],
        help="Invocation mode",
    )
    ap.add_argument(
        "--output",
        default=None,
        help="Output JSON path (default: eval/results/<timestamp>_<profile>.json)",
    )
    args = ap.parse_args()

    # flags is a plain dictionary, e.g. {"search_mode": "dense", ...}
    # Resolve the selected feature flags and load/validate the YAML questions.
    flags = PROFILES[args.profile]
    goldens = load_goldens(args.questions)

    # A list comprehension: build a new list, keeping items that pass the test.
    # Caution: a misspelled filter is not rejected; only baseline questions remain.
    # Keep questions tagged for the requested feature plus baseline controls.
    if args.filter:
        goldens = [
            g
            for g in goldens
            if g.demonstrates_feature in (args.filter, "baseline")
        ]

    ## DIFFERENCE BETWEEN PROFILE AND FILTER:
    # PROFILES controls the feature set/flags (e.g. naive, hybrid, hybrid+rerank etc).
    # FILTER controls which questions are run (e.g. only "sql" questions).
    # --filter matches the demonstrates_feature field in seed questions yaml, while --profile controls the flags passed to the application. The two are independent.

    # python -m eval.run_ragas --profile naive --filter hyde --mode service
    #   It runs the app with basic dense search, asks only the hyde and baseline questions (9 in total), and calls the app's Python function directly. The other mode, api, would go over HTTP, but it isn't implemented yet.

    # The easy mistake is that --filter hyde does not turn HyDE on. It only selects questions. In the command above HyDE is off, because naive disables it.
    # To see whether HyDE helps, keep the filter the same and change the profile:
    # python -m eval.run_ragas --profile hybrid+rerank --filter hyde
    # python -m eval.run_ragas --profile hybrid+rerank+hyde --filter hyde
    # Both runs ask the same questions, and the only setting that differs is HyDE.

    # You only need to ask three things about a run:

    # Which questions? --filter checks each question's demonstrates_feature field in seed questions yaml.
    # How should the app answer them? --profile sets the switches (which all features will be run. example: hybrid+rerank+crag runs hybrid and rerank and Crag).
    # Can this question run at all? intent (field on seed questions yaml), together with --mode, decides that.

    # Service mode calls the application code directly. HTTP/API execution is
    # intentionally unavailable until Phase B is implemented.
    if args.mode == "service":
        invoker = ServiceInvoker()
    else:
        print("API mode not yet implemented (Phase B).", file=sys.stderr)
        sys.exit(1)

    # Successful calls become evaluation rows; skipped calls are recorded
    # separately so they do not stop the rest of the question set.
    rows: list[dict] = []
    skipped: list[dict] = []

    # g is one Golden object (see schema.py). Questions run one at a time.
    for g in goldens:
        try:
            resp, chunks = invoker.invoke(g.question, flags, g.intent)
        except SkippedIntent as e:
            skipped.append({"id": g.id, "reason": str(e)})
            continue
        # Catches any other error so one bad question does not stop the run.
        # Caution: real crashes end up in "skipped" and are left out of the averages.
        except Exception as e:
            skipped.append({"id": g.id, "reason": f"error: {e}"})
            continue

        # One dictionary per answered question. resp is the app's response and
        # chunks are the retrieved pieces of documents.
        # Map the question, system response, retrieved contexts, and expected
        # answer/source data into the shape consumed by the Ragas adapter.
        rows.append(
            {
                "id": g.id,
                "demonstrates_feature": g.demonstrates_feature,
                "intent": g.intent,
                "question": g.question,
                "answer": resp.answer,
                "contexts": [c.text for c in chunks],
                # The "correct answer" for RAGAS is only the keywords joined by commas,
                # not a full sentence, so treat context scores with care.
                "ground_truth": ", ".join(g.golden_answer_keywords),
                "actual_sources": resp.sources,
                "golden_sources": g.golden_sources,
                "forbidden_keywords": g.forbidden_keywords,
            }
        )

    # Scoring happens once for all rows. It calls a paid LLM. If it crashes
    # here, nothing has been saved yet.
    # Do not call the metric runner with an empty dataset.
    metrics = run_ragas(rows) if rows else []

    # zip pairs the first row with the first score, the second with the second,
    # and so on. This relies on RAGAS keeping the input order.
    # Attach each metric result and the project's additional answer/source
    # checks to its corresponding row.
    for row, m in zip(rows, metrics):
        row["ragas_metrics"] = m
        row["forbidden_check"] = forbidden_keywords_check(
            row["answer"], row["forbidden_keywords"]
        )
        row["source_overlap"] = source_overlap(
            row["actual_sources"], row["golden_sources"]
        )

    # Use one UTC timestamp for both the report name and its payload metadata.
    timestamp = datetime.datetime.now(datetime.timezone.utc)
    # "A if condition else B": use --output if given, otherwise a timestamped name.
    out_path = (
        Path(args.output)
        if args.output
        else Path(
            f"eval/results/{timestamp:%Y%m%dT%H%M%SZ}_{args.profile}.json"
        )
    )
    # Create eval/results (or the chosen output directory) if it does not exist.
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Combine run settings, per-question results, skips, and overall metrics.
    payload = {
        "profile": args.profile,
        "flags": flags,
        "timestamp_utc": timestamp.isoformat().replace("+00:00", "Z"),
        "filter": args.filter,
        "mode": args.mode,
        "rows": rows,
        "skipped": skipped,
        "aggregate": aggregate(rows),
    }

    # Serialize non-JSON-native values as strings, then print a human-readable
    # summary and the path to the saved machine-readable report.
    out_path.write_text(json.dumps(payload, indent=2, default=str))
    print_table(payload)
    print(f"\nWrote: {out_path}")


# True when this file is run directly, False when another file imports it.
if __name__ == "__main__":
    # Run the CLI only when this file is executed directly or with -m.
    main()
