"""Redis-backed sliding-window rate-limiting helpers."""

import time

from upstash_redis import Redis
from app.config import settings

# Reuse one Redis client per application process.
_redis_client: Redis | None = None

def get_redis_client() -> Redis:
    """Create the Redis client on first use, then reuse it."""
    global _redis_client
    if _redis_client is None:
        _redis_client = Redis(
            url=settings.upstash_redis_url,
            token=settings.upstash_redis_token,
        )
    return _redis_client



class RateLimiter:
    """Count requests in a moving time window using a Redis sorted set."""

    def __init__(self, max_requests: int, window_seconds: int = 60):
        """Set the maximum allowed requests and the window duration."""
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    def is_allowed(self, key: str) -> tuple[bool, int, int]:
        """Return (allowed, remaining, request_count) for this Redis key."""
        client = get_redis_client()
        now = time.time()
        window_start = now - self.window_seconds

        pipe = client.pipeline()
        # Remove expired entries, add this request, count the window, and set key expiry.
        pipe.zremrangebyscore(key, 0, window_start)
        pipe.zadd(key, {str(now): now})
        pipe.zcard(key)
        pipe.expire(key, self.window_seconds)
        results = pipe.exec()

        # zcard is the third queued command, so its result is at index 2.
        request_count: int = results[2]  # type: ignore[assignment]
        remaining = max(0, self.max_requests - request_count)
        allowed = request_count <= self.max_requests

        return allowed, remaining, request_count

    
def is_allowed_ip(ip: str, route: str, limit: int, window_seconds: int) -> tuple[bool, int, int]:
    """Apply a separate request limit for each IP address and route."""
    limiter = RateLimiter(max_requests=limit, window_seconds=window_seconds)
    key = f"rate_limit:ip:{ip}:{route}"
    return limiter.is_allowed(key)


def is_allowed_user(
    user_id: str, limit: int = 20, window_seconds: int = 60
) -> tuple[bool, int, int]:
    """Apply a request limit per user, defaulting to 20 requests per minute."""
    limiter = RateLimiter(max_requests=limit, window_seconds=window_seconds)
    key = f"rate_limit:user:{user_id}"
    return limiter.is_allowed(key)