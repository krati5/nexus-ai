# Understanding `eval/profiles.py`

[`eval/profiles.py`](../eval/profiles.py) defines named feature configurations for evaluation runs. A profile is a dictionary of settings that the evaluation runner passes to its invoker for each question.

The command-line runner imports `PROFILES`, uses its keys as the valid `--profile` choices, and passes the selected settings to `invoker.invoke()`. The profile describes which options to request; it does not implement retrieval or RAG features itself.

## Settings in each profile

| Setting | Meaning |
|---|---|
| `search_mode` | Retrieval strategy requested by the profile: `dense`, `sparse`, or `hybrid`. |
| `enable_hyde` | Whether to request HyDE (Hypothetical Document Embeddings) query expansion. |
| `enable_rerank` | Whether to request reranking of retrieved results. |
| `enable_crag` | Whether to request CRAG (Corrective RAG) behavior. |
| `enable_self_reflective` | Whether to request the self-reflective answer flow. |
| `top_k` | Requested number of result chunks. How this limit is applied depends on the invoker. |

The feature switches are booleans. A profile with a feature set to `False` acts as a control for that feature, while a profile with it set to `True` requests that feature.

## Profiles currently defined

| Profile | Search mode | HyDE | Rerank | CRAG | Self-reflective | Purpose |
|---|---|---:|---:|---:|---:|---|
| `naive` | Dense | Off | Off | Off | Off | Baseline dense-retrieval comparison. |
| `sparse_only` | Sparse | Off | Off | Off | Off | Compare sparse retrieval on its own. |
| `hybrid` | Hybrid | Off | Off | Off | Off | Hybrid retrieval without the optional enhancements. |
| `hybrid+rerank` | Hybrid | Off | On | Off | Off | Measure the effect of reranking hybrid results. |
| `hybrid+rerank+hyde` | Hybrid | On | On | Off | Off | Add HyDE to hybrid retrieval and reranking. |
| `hybrid+rerank+crag` | Hybrid | Off | On | On | Off | Add CRAG to hybrid retrieval and reranking. |
| `all` | Hybrid | On | On | On | On | Request all feature switches represented by this module. |

All profiles currently request `top_k=5`.

## How to run a profile

The profile name is passed to the evaluation command:

```powershell
uv run python -m eval.run_ragas --profile naive
uv run python -m eval.run_ragas --profile hybrid+rerank
uv run python -m eval.run_ragas --profile all
```

The Makefile also provides named targets for common profiles, such as `make eval-baseline`, `make eval-hybrid`, and `make eval-rerank`.

## How profiles support comparisons

To evaluate whether a feature helps:

1. Use the same questions and evaluation settings.
2. Run a control profile, such as `hybrid`.
3. Run a profile that changes the feature under study, such as `hybrid+rerank`.
4. Compare per-question results and aggregate metrics.

Keeping profiles explicit makes it easier to tell which feature combination produced a result. The `--filter` option in the runner can limit a run to questions tagged for a feature, while retaining baseline questions.

## Adding a profile

When adding an entry to `PROFILES`:

1. Choose a descriptive, unique name.
2. Include the same setting keys used by the existing profiles.
3. Change only the options needed for the comparison, so the profile's effect is understandable.
4. Add or select golden questions that exercise the feature.
5. Add a Makefile target if the profile should have a convenient named command.
6. Run the evaluation and verify that the invoker actually applies each option.

Because `run_ragas.py` builds its command-line choices from `PROFILES.keys()`, a new profile name is accepted by the CLI automatically. The application behavior still depends on the evaluation invoker reading and applying the profile values.

## Current workspace note

The current `eval` directory does not include the `eval.invokers` module imported by the runner. Therefore, profile dictionaries can be inspected and the CLI can derive valid names from them, but the complete evaluation cannot run in this workspace until the invoker and the runner's other missing support modules are available.
