# Understanding `eval/post_checks.py`

[`eval/post_checks.py`](../../eval/post_checks.py) contains deterministic checks that complement the LLM-based RAGAS scores. It checks generated answers for forbidden terms and compares cited sources with the expected source filenames.

## `forbidden_keywords_check(answer, forbidden)`

This function:

1. Converts the answer to lowercase.
2. Searches for each forbidden keyword, also case-insensitively.
3. Returns whether the answer passed and which terms matched.

Example:

```python
forbidden_keywords_check(
    "The secret value is hidden.",
    ["SECRET"],
)
# {"passed": False, "hits": ["SECRET"]}
```

Matching is a simple substring check, not a whole-word or semantic check. For example, a short forbidden string may match inside a longer word. If no forbidden terms are supplied, the result passes with an empty `hits` list.

## `source_overlap(actual, golden)`

This function checks how many expected source files were cited:

1. Normalize each source name by trimming whitespace, lowercasing it, removing directory components, and removing the final file extension.
2. Convert actual and expected names to sets, so duplicate citations count once.
3. Find the intersection of those sets.
4. Return an overlap ratio, matched names, and expected names that were missed.

`overlap_pct` is calculated as:

```text
number of matched expected source names / number of unique expected source names
```

The value is rounded to three decimal places. If the expected-source list is empty, the function uses a denominator of one to avoid division by zero, resulting in a zero overlap score.

This check compares normalized filenames only. It does not evaluate whether a source semantically supports the answer, and it does not penalize extra actual sources in the percentage.

## How the runner uses these checks

After RAGAS metrics are calculated, [`eval/run_ragas.py`](../../eval/run_ragas.py) attaches:

- `forbidden_check`: the pass/fail result and matching forbidden terms.
- `source_overlap`: the overlap ratio, matched expected names, and missed expected names.

These are separate from RAGAS metric scores, which are added to the same result row.
