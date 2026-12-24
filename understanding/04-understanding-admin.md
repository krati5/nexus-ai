# Understanding `app/api/admin.py`

[`app/api/admin.py`](../app/api/admin.py) defines administrative API endpoints for checking service health and inspecting or clearing application caches.

## How the routes get their URL

The module creates a FastAPI `APIRouter`:

```python
router = APIRouter(tags=["admin"])
```

In [`app/main.py`](../app/main.py), the router is registered with the `/admin` prefix. FastAPI combines that prefix with each route path defined in this file:

| Method | Full path | Purpose | Admin authentication |
|---|---|---|---|
| `GET` | `/admin/health` | Check configured service dependencies | No dependency declared here |
| `GET` | `/admin/cache/stats` | Read cache counters | `require_admin` |
| `POST` | `/admin/cache/clear` | Clear the caches | `require_admin` |

The router's `tags=["admin"]` groups these endpoints under “admin” in the generated API documentation. The tag itself does not apply access control.

## Imports and shared objects

- `asyncio` is used to run the health checks together.
- `Any` annotates the health response dictionary.
- `APIRouter` and `Depends` come from FastAPI.
- `logger` records health-check failures at debug level.
- `settings` supplies the dependency URLs and API credentials.
- `User` and `require_admin` are intended to identify the authenticated administrator for the cache endpoints.
- `query_cache` is the cache interface used by the stats and clear endpoints.

## Service health checks

Each `_ping_*` helper checks one dependency and returns a boolean:

| Helper | What it checks |
|---|---|
| `_ping_postgres()` | Opens a PostgreSQL connection, runs `SELECT 1`, then closes the cursor and connection. |
| `_ping_qdrant()` | Connects to Qdrant and requests the collections list. |
| `_ping_redis()` | Sends Redis a `PING`. |
| `_ping_openai()` | Requests the OpenAI model list using the configured API key. |
| `_ping_tavily()` | Calls the project's web-search function with `"health check"`. A `ValueError` is treated as healthy, which the code documents as the Tavily key not being configured. |

Each helper catches exceptions, logs a debug message, and returns `False` when its check fails. The PostgreSQL, Qdrant, and Redis clients use a two-second timeout in the code.

`health_check()` passes all five helpers to `asyncio.gather(..., return_exceptions=True)`. It converts each result to a boolean, treating an unexpected exception as `False`. It reports `"ok"` only when all five checks pass; otherwise it reports `"degraded"`.

The response shape is:

```json
{
  "status": "ok",
  "qdrant": true,
  "postgres": true,
  "redis": true,
  "openai": true,
  "tavily": true
}
```

The booleans in this example are illustrative; actual values depend on the checks.

### Health-check implementation detail

#### `async` and `await`

- `async def` defines an **asynchronous function**. Calling it creates a coroutine, which runs when it is awaited or scheduled.
- `await` means “wait for this asynchronous operation to finish.” While it waits, Python can let other asynchronous work run.
- The **event loop** is the coordinator that keeps track of these tasks. It can switch between tasks while they are waiting, but it does not automatically move code to another thread.

#### `asyncio.gather`

`asyncio.gather(check_a(), check_b())` schedules both coroutines and waits for their results. It returns results in the same order as the arguments. In this file, `return_exceptions=True` means an unexpected exception is returned as a result instead of immediately stopping the gather; `health_check()` can then report the other checks too.

`gather` helps checks overlap when they use **non-blocking asynchronous operations**. But `async` on a function does not make every operation inside it asynchronous:

- `_ping_openai()` awaits an asynchronous client request. While the request is waiting on the network, the event loop can run other tasks.
- The PostgreSQL, Qdrant, Redis, and web-search helpers call synchronous client methods. A synchronous method runs normally on the event-loop thread and holds it until that call returns. Other asynchronous tasks may have to wait during that time.

So `gather` organizes the checks together, but it cannot prevent those synchronous calls from blocking. This is asynchronous concurrency, not a promise that all five checks run simultaneously or on separate threads. To avoid blocking, code can use asynchronous clients or move synchronous work to a worker thread.

#### `asyncio.run`

`asyncio.run(main())` is a convenient way for a regular Python program to start an event loop, run an asynchronous entry-point function until it finishes, and then close the loop. It is normally used at the top level of a script. FastAPI already runs the event loop for request handlers, so handlers such as `health_check()` should `await` asynchronous work rather than call `asyncio.run()` themselves.

#### In short

```python
async def main():
    results = await asyncio.gather(check_a(), check_b())

asyncio.run(main())  # For a regular script, not inside a FastAPI handler
```

The health endpoint also has no `Depends(require_admin)` parameter in this file. It is therefore not protected by this module's admin dependency, unlike the cache endpoints. Consider that when deciding whether dependency status should be publicly available.

## Cache statistics

`cache_stats()` calls `query_cache.stats()` and returns counters for five cache groups:

| Response key | Counter group |
|---|---|
| `embedding` | `embedding` |
| `rag` | `rag_answer` |
| `sql_gen` | `sql_gen` |
| `sql_result` | `sql_result` |
| `intent_router` | `intent` |

The nested `_tier()` helper returns `hits`, `misses`, `sets`, and `hit_rate` for each group. It supplies zero defaults when a counter is absent and converts the values to `int` or `float`. The endpoint requires `User = Depends(require_admin)`.

## Clearing caches

`cache_clear()` also requires `require_admin`. It calls `query_cache.clear()` and returns both a success status and the clear operation's result:

```json
{
  "status": "ok",
  "cleared": "result from query_cache.clear()"
}
```

The `cleared` value above is illustrative; its actual type and value are determined by the cache service.

## Current workspace note

In this workspace, the code imports `app.middleware.auth`, `app.services.query_cache_service`, and `app.services.web_search`, but those modules are not present in the current `app` file tree. Unless they are supplied elsewhere at runtime, importing this router will fail before these endpoints can be served. The admin module depends on those implementations for authorization, cache operations, and the Tavily check.
