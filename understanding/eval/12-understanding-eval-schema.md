# Understanding `eval/schema.py`

[`eval/schema.py`](../../eval/schema.py) defines the rules for evaluation questions and loads them from a YAML file. It uses Pydantic to check that each question has the expected fields and values before the evaluation code uses it.

The question records themselves live in files such as [`eval/seed_questions.yaml`](../../eval/seed_questions.yaml).

## Allowed labels

The `INTENT` and `FEATURE` definitions use Python's `Literal` type. `Literal` restricts a value to one of a fixed set of strings.

### `INTENT`

Allowed query types are:

- `rag`: answer using retrieved documents.
- `sql`: answer using a database query.
- `hybrid`: use a combination of query approaches.
- `web_fallback`: use the web-search fallback path.

### `FEATURE`

Allowed feature labels are:

```text
baseline, sparse, dense, hybrid, rerank, hyde, crag, self_rag,
sql, hybrid_rag_sql, security, wild
```

Each question's `demonstrates_feature` value must match one of these labels exactly.

## The `Golden` model

`Golden` is a Pydantic model representing one evaluation question. Each YAML list item is validated against this model.

| Field | Meaning and validation |
|---|---|
| `id` | Required question identifier matching `q-` followed by exactly three digits, such as `q-001`. |
| `question` | Required, non-empty natural-language question. |
| `intent` | Required; must be one of the `INTENT` values. |
| `golden_sources` | Required, non-empty list of expected source document names. |
| `golden_answer_keywords` | Required, non-empty list of terms expected in an acceptable answer. |
| `demonstrates_feature` | Required; must be one of the `FEATURE` values. |
| `expected_baseline` | Required; must be either `pass` or `fail`. |
| `expected_with_feature` | Required; the only allowed value is `pass`. |
| `notes` | Required text explaining the case or expected behavior. |
| `forbidden_keywords` | Optional list of terms that should not appear; defaults to an empty list. |

In Pydantic, `Field(...)` means a field is required. `min_length=1` on a string or list rejects an empty value. The `pattern` constraint on `id` checks its format.

The model validator `check_expected_with_feature()` explicitly checks that `expected_with_feature` is `"pass"`. Since the field is already typed as `Literal["pass"]`, Pydantic normally rejects any other value before this validator can see it; the validator restates that rule as an explicit invariant.

## The `load_goldens()` function

`load_goldens(path)` accepts either a string path or a `Path` and performs these steps:

1. Convert the argument to a `Path`.
2. Read the file as UTF-8.
3. Parse YAML with `yaml.safe_load()`.
4. Require the YAML root value to be a list.
5. Validate each list entry as a `Golden` model.
6. Reject repeated question IDs.
7. Warn if any allowed feature category has no questions.
8. Return the validated questions as a list of `Golden` objects.

Malformed YAML, a non-list root, invalid fields, or duplicate IDs stop loading with an error. Missing feature categories only produce a warning, because some categories may intentionally have no evaluation cases.

The feature-coverage warning compares the set of feature labels present in the questions with the complete set of values declared by `FEATURE`.

## Example

```python
from eval.schema import load_goldens

questions = load_goldens("eval/seed_questions.yaml")
for question in questions:
    print(question.id, question.intent, question.question)
```

After loading, each `question` is a validated `Golden` object, so code can access fields such as `question.golden_sources` and `question.expected_baseline` as typed attributes.
