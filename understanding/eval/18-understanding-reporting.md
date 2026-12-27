# Understanding `eval/reporting.py`

[`eval/reporting.py`](../../eval/reporting.py) summarizes per-question evaluation rows. It computes arithmetic means for the configured RAGAS metrics and prints a Markdown-style table to the terminal.

## `METRIC_KEYS`

`METRIC_KEYS` lists the metrics included in the aggregate:

- `faithfulness`
- `context_precision`
- `context_recall`
- `answer_relevancy`

Adding a metric to a RAGAS adapter does not automatically add it to the aggregate or printed table; update this list and the table if the new metric should be reported there.

## `aggregate(rows)`

For each configured metric, `aggregate()`:

1. Reads that metric from each row's `ragas_metrics` dictionary.
2. Ignores rows without metric data and values set to `None`.
3. Computes the arithmetic mean of the remaining values.
4. Rounds the mean to three decimal places.
5. Returns `None` if no values were available.

It also counts rows whose `forbidden_check.passed` value is explicitly false. If a row has no `forbidden_check`, it defaults to passed and does not add a violation.

The returned dictionary contains the four metric means plus `forbidden_violations`. It does not aggregate `source_overlap`.

## `print_table(payload)`

This function expects the full report payload created by `eval/run_ragas.py`. It prints:

1. The profile and invocation mode.
2. The number of skipped questions.
3. A header for per-question metrics and forbidden-term status.
4. One row per successfully evaluated question.
5. An aggregate row with metric means and the violation count.

If there are no result rows, it prints a message that all questions were skipped and returns without printing the aggregate row.

The table is intended as a quick human-readable summary. The JSON file written by the runner retains the detailed row and aggregate data for later analysis.

## Expected data shape

Each successful row should contain its ID, feature name, a `ragas_metrics` mapping, and a `forbidden_check` mapping. The payload also needs `profile`, `mode`, `skipped`, `rows`, and `aggregate` keys.

The function formats metric values as decimal numbers for display. It assumes metric values have already been produced in a display-compatible form by the RAGAS adapter and run pipeline.
