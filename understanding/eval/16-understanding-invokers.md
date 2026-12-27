# Understanding `eval/invokers.py`

[`eval/invokers.py`](../../eval/invokers.py) defines the interface that an evaluation runner uses to ask the application a question. It currently provides a direct in-process service adapter; it does not make HTTP requests.

## `SkippedIntent`

`SkippedIntent` is a custom exception used when an evaluation case cannot run in the selected mode. The runner catches it separately from other exceptions and records the reason under `skipped`, rather than treating an unsupported intent as a generated answer.

Examples in service mode:

- An intent outside the supported set is skipped.
- A `web_fallback` question is skipped when `TAVILY_API_KEY` is not configured.

## `Invoker`

`Invoker` is an abstract base class that defines the method an evaluation adapter must implement:

```python
invoke(question, flags, intent) -> (response, retrieved_chunks)
```

The response contains the answer and source information. The retrieved chunks provide the context used by RAGAS and the other evaluation checks.

Defining a common method lets the runner use different invocation strategies without changing its question loop. A future API-based implementation could follow the same interface.

## `ServiceInvoker`

`ServiceInvoker` directly calls the application service, avoiding an HTTP round trip during evaluation.

### Supported intents

The `SUPPORTED_INTENTS` set currently contains:

- `rag`
- `web_fallback`

Other intents, such as `sql` or `hybrid`, raise `SkippedIntent` in this adapter. This does not necessarily mean the application cannot handle them; it means this evaluation invoker does not currently handle them.

### Invocation flow

1. Check that the question's intent is supported.
2. If the intent is `web_fallback`, check that the Tavily API key is configured.
3. Call `run_rag_with_trace_no_cache(question, flags)`.
4. Return the application's response and retrieved chunks to the runner.

The no-cache service call is used so evaluation runs exercise the configured retrieval/answer path and can inspect the retrieval trace.

## How it fits into an evaluation run

[`eval/run_ragas.py`](../../eval/run_ragas.py) creates a `ServiceInvoker` in `service` mode and calls `invoke()` for each golden question. Successful results become evaluation rows. `SkippedIntent` results go into the skipped list, while other invocation exceptions are also recorded as skipped with an error reason.

The runner's `api` mode is not implemented yet, so the current adapter is the available invocation path.
