# Understanding `eval/ragas_adapter.py`

[`eval/ragas_adapter.py`](../../eval/ragas_adapter.py) bridges the evaluation runner's result rows to RAGAS. It builds a RAGAS-compatible dataset, configures the grader model and embeddings, runs a chosen set of metrics, and converts the results into dictionaries.

The adapter calculates scores; it does not decide whether a score passes a project threshold. Pass/fail rules and report aggregation belong in the surrounding evaluation workflow.

## Metrics selected

The `METRICS` list currently asks RAGAS to calculate:

| Metric | What it evaluates |
|---|---|
| `faithfulness` | Whether answer claims are supported by the retrieved context rather than invented or unsupported. |
| `context_precision` | Whether useful retrieved context is ranked ahead of less useful context, using the reference to judge relevance. |
| `context_recall` | Whether the retrieved context contains the information needed to cover the reference answer. |
| `answer_relevancy` | Whether the generated response addresses the user's question. |

These are LLM/embedding-based quality estimates, not guaranteed facts. Their exact behavior, required input columns, and metric APIs can depend on the installed RAGAS version. Calibrate thresholds against human-reviewed examples before using scores as release gates.

## `_get_ragas_llm()`

This helper creates the LLM used by RAGAS for metrics that require an LLM judge:

1. It reads the key from `settings.openai_api_key`.
2. `os.environ.setdefault()` writes that value to `OPENAI_API_KEY` only if the process has not already set that variable. An existing environment value is preserved.
3. `llm_factory()` creates the RAGAS LLM using `settings.llm_model_grader`.

The grader model is configured separately from the answer-generation model so evaluation can use a model selected for judging.

## `_get_ragas_embeddings()`

This helper creates `OpenAIEmbeddings` using the configured embedding model and OpenAI key. `LangchainEmbeddingsWrapper` adapts that LangChain embeddings object to the interface expected by RAGAS.

## `build_dataset(rows)`

The evaluation runner passes successful question/answer rows to this function. It converts a list of row dictionaries into a Hugging Face `Dataset` with four columns:

| RAGAS column | Value taken from each input row |
|---|---|
| `user_input` | `question` |
| `response` | `answer` |
| `retrieved_contexts` | `contexts` |
| `reference` | `ground_truth` |

`Dataset.from_dict()` takes one list per column. Each list is built in the same input order, keeping the question, answer, contexts, and reference together for each evaluation case.

The function expects every row to contain those four keys. Missing keys or inconsistent input values raise an error; this function does not validate or repair them.

### Reference-data quality

The current evaluation runner sets `ground_truth` by joining `golden_answer_keywords` into a comma-separated string. That may be a weak reference for metrics that compare retrieved context or answer content with a reference answer. For more dependable context precision/recall and answer scoring, store a human-reviewed reference answer (or other suitable reference evidence) and pass it through consistently.

## `run(rows)`

`run()` performs the evaluation:

1. Returns an empty list immediately when there are no successful rows.
2. Converts rows to a RAGAS dataset with `build_dataset()`.
3. Calls `ragas.evaluate()` with the configured metrics, grader LLM, and embeddings.
4. Converts the RAGAS result table into a list of dictionaries, one result record per evaluated row.

The surrounding runner attaches these metric dictionaries to the original result rows. Exceptions from RAGAS, OpenAI, dataset creation, or conversion are not caught here and will propagate to the caller.

## Configuration and dependencies

The adapter depends on:

- Application settings for the grader model, embedding model, and OpenAI key.
- RAGAS for the evaluator and metrics.
- Hugging Face `datasets` for `Dataset`.
- LangChain OpenAI embeddings and the RAGAS LangChain wrapper.

Keep these packages and their versions compatible with each other. The RAGAS dependency is listed as a development dependency in [`pyproject.toml`](../../pyproject.toml); verify that the other directly imported packages are available in the evaluation environment too.

## What this adapter does not do

- It does not retrieve documents or generate the answer; the evaluation invoker supplies those results.
- It does not apply score thresholds or mark each metric as pass/fail.
- It does not catch API, dependency, or data-format failures.
- It does not guarantee that the RAGAS result has the same number or order of rows as the input; the caller currently associates metric rows with source rows by order.

The supporting evaluation modules are present in the current workspace. Running the full command still requires compatible evaluation dependencies, a configured grader/embedding API key, and the application services used by the invoker.
