# Understanding `app/api/query.py`

[`app/api/query.py`](../app/api/query.py) defines two authenticated FastAPI endpoints: one processes a user question, and the other resumes a graph run with a SQL-approval decision.

## Router and token estimate

The router uses the `"query"` tag for API documentation. `_estimate_tokens()` adds the question's measured token count to the configured reserved output-token budget.

## `SqlExecuteRequest`

This Pydantic model is the request body for the SQL-resume endpoint:

- `query_id` identifies the graph thread that was paused.
- `approved` carries the user's approval decision.

Both fields are required.

## `POST /query`

The `query()` endpoint accepts a validated `QueryRequest` and obtains the authenticated user through `get_current_user`.

### Request flow

1. Apply the per-user request-rate check using the configured limit and time window. A denied request returns HTTP `429`.
2. Estimate token usage and check the user's remaining daily budget. If the estimate exceeds the available budget, return HTTP `429` with the remaining and estimated counts.
3. Restructure the question before downstream processing.
4. Run the input-safety check. A rejected request returns HTTP `400`.
5. Run inbound content moderation and redaction. A rejected request also returns HTTP `400`; the returned moderated text is passed to the graph.
6. Copy the retrieval options from `QueryRequest` into a `flags` dictionary.
7. Generate a UUID for the graph thread and call `graph.invoke()` with the moderated question, username, and flags.
8. If the graph returns an interrupt, create a response with an empty answer and a `PendingSQLBlock`. The block carries the SQL and explanation from the interrupt, plus the thread ID needed to resume it.
9. Otherwise, map the graph's answer, sources, confidence, cache status, and metadata into `ChatResponse`.
10. Moderate and redact the outgoing answer. If output moderation rejects it, return HTTP `500`.
11. Consume the estimated token budget after graph execution and output checks succeed, then return the response.

The budget consumed is the estimate calculated at the beginning of the endpoint, not a later measurement of actual model usage.

## `POST /query/sql/execute`

The `execute_sql()` endpoint also requires an authenticated user. It uses `query_id` as the LangGraph `thread_id` and resumes that paused graph with the supplied `approved` boolean.

The resumed graph result is mapped to `ChatResponse`. If the result has no `final_answer`, the endpoint uses `"SQL query was not approved."` as its default answer.

## Response models and graph behavior

Both endpoints return `ChatResponse`. The query endpoint can also return a pending SQL block when the graph pauses for approval. The API layer does not implement retrieval or SQL generation itself; it passes work to the graph and adapts the graph state into the public response model.
