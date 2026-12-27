# Understanding `eval/run_ragas.py`

[`eval/run_ragas.py`](../eval/run_ragas.py) is the command-line entry point for running the project's evaluation questions against the application. It collects each response, runs Ragas metrics and additional checks, then writes a JSON report and prints a summary.

## What this runner evaluates

The runner uses question definitions loaded by [`eval/schema.py`](../eval/schema.py). For each question it asks the application for a response, records the answer and retrieved context, compares the response against expected data, and places the result in a report.

The `--profile` option selects the application's feature configuration from `PROFILES`. A profile represents a set of flags used during the run, so different profiles can be compared using the same questions.

## Command-line options

| Option | Meaning |
|---|---|
| `--profile` | Required. Must match a key in `PROFILES`; the available choices are supplied dynamically from that mapping. |
| `--questions` | YAML question file to load. Defaults to `eval/seed_questions.yaml`. Relative paths are resolved from the current working directory. |
| `--filter` | Optional feature label. Selects questions whose `demonstrates_feature` matches that label, plus all questions labeled `baseline`. |
| `--mode` | Invocation method: `service` or `api`. The default `service` mode is implemented; `api` currently prints a message and exits with status 1. |
| `--output` | Optional JSON output path. By default, the runner creates a timestamped file under `eval/results/`. |

Example:

```powershell
uv run python -m eval.run_ragas --profile naive
```

The repository's Makefile also provides evaluation targets that invoke this module with selected profiles.

## What `main()` does

1. **Parse arguments.** `argparse` validates the requested profile and mode against their allowed choices.
2. **Load configuration and questions.** The profile name selects its feature flags, and `load_goldens()` reads and validates the YAML question list.
3. **Apply the optional filter.** If `--filter` is set, matching feature questions are kept along with baseline questions.
4. **Choose the invoker.** `service` creates a `ServiceInvoker`. `api` is not implemented yet, so the script exits before making requests in that mode.
5. **Invoke each question.** The runner sends the question, selected flags, and intent to the invoker.
6. **Record skipped questions.** A `SkippedIntent` or another exception from an invocation is stored with the question ID and a reason. The runner continues to later questions instead of stopping the entire batch.
7. **Build result rows.** Successful responses are converted to dictionaries containing question data, answer, contexts, source names, and evaluation expectations.
8. **Run metrics and extra checks.** If there are successful rows, `run_ragas()` calculates metric results. The runner also runs the forbidden-keyword check and source-overlap check for each row.
9. **Aggregate and save.** It builds an overall aggregate, writes the full JSON payload, prints a table, and prints the output path.

## Per-question report fields

| Field | What the runner stores |
|---|---|
| `id` | The question's stable ID, such as `q-001`. |
| `demonstrates_feature` | Feature category associated with the question. |
| `intent` | Query path requested for the question, such as `rag` or `sql`. |
| `question` | Text sent to the application. |
| `answer` | Answer returned by the application. |
| `contexts` | Text from the chunks returned by the invoker. |
| `ground_truth` | `golden_answer_keywords` joined into one comma-separated string. This is not a full reference answer. |
| `actual_sources` | Source names returned with the application response. |
| `golden_sources` | Expected source names from the question definition. |
| `forbidden_keywords` | Terms passed to the forbidden-keyword check. |
| `ragas_metrics` | Metrics returned by the Ragas adapter. |
| `forbidden_check` | Result of checking the answer for forbidden terms. |
| `source_overlap` | Result of comparing actual sources with expected sources. |

Rows that could not be invoked are kept in a separate `skipped` list rather than receiving a normal result row.

## Output file and top-level JSON

Unless `--output` is supplied, the output filename uses the current UTC time and profile:

```text
eval/results/YYYYMMDDTHHMMSSZ_<profile>.json
```

The runner creates the output directory if needed. The JSON file contains:

- `profile` and its `flags`.
- `timestamp_utc`, stored as an ISO timestamp ending in `Z`.
- The selected `filter` and `mode`.
- `rows`: successful per-question results.
- `skipped`: questions not run successfully and their reasons.
- `aggregate`: overall results computed from the successful rows.

`default=str` in `json.dumps()` allows values that are not directly JSON-serializable to be written as strings.

## Error behavior

Exceptions raised during an individual invocation are recorded as skipped items. Errors outside that `try` block—such as an invalid question file, a Ragas metric failure, or a file-write error—are not caught here and will stop the run with an error.

If there are no successful rows, the Ragas adapter is not called; the output still contains skipped entries and an aggregate computed from an empty row list.

## Current workspace note

In the current workspace, the `eval` directory does not contain several modules imported by this runner: `eval.invokers`, `eval.post_checks`, `eval.profiles`, `eval.ragas_adapter`, and `eval.reporting`. Unless those modules are supplied elsewhere at runtime, importing `eval.run_ragas` will fail before the evaluation can start.
