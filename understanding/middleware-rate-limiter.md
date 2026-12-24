# Understanding `app/middleware/rate_limiter.py`

[`app/middleware/rate_limiter.py`](../app/middleware/rate_limiter.py) provides helpers that count requests in Redis and decide whether a caller is still within a limit.

## Redis client

`get_redis_client()` lazily creates a Redis client the first time it is needed, using `settings.upstash_redis_url` and `settings.upstash_redis_token`. It then reuses that client within the current Python process.

The request counts themselves are stored in Redis, not in this Python variable. This lets processes that use the same Redis service share rate-limit counts.

## Sliding-window check

`RateLimiter(max_requests, window_seconds)` configures a maximum number of requests over a time window. `is_allowed(key)` uses a Redis sorted set for that key:

1. Remove entries older than the active time window.
2. Add the current request with its timestamp.
3. Count the entries still in the window.
4. Set an expiration on the Redis key so old keys can eventually be removed.
5. Allow the request if the count is no greater than `max_requests`.

The result is a three-item tuple:

```text
(allowed, remaining, request_count)
```

- `allowed`: `True` if the request count is within the limit.
- `remaining`: how many requests are left before reaching the limit, never below zero.
- `request_count`: the number of requests counted in the current window.

## Convenience functions

### `is_allowed_ip(ip, route, limit, window_seconds)`

Creates a key in the form `rate_limit:ip:<ip>:<route>`. That means each IP address gets a separate count for each route. It returns the same three-item tuple as `RateLimiter.is_allowed()`.

### `is_allowed_user(user_id, limit=20, window_seconds=60)`

Creates a key in the form `rate_limit:user:<user_id>`. By default, it allows up to 20 requests per user in a 60-second window. Because the key has no route in it, that default count is shared across routes that use this helper for the same user.

## What this module does not do

These are utility functions, not a FastAPI middleware class. They do not automatically limit requests just by being imported. An API route or dependency must call one of the helpers and decide how to respond when `allowed` is `False`.

The current application code does not call these helpers, so the rate limits are not automatically enforced by the routes at present.
