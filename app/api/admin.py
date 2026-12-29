import asyncio
from typing import Any

from fastapi import APIRouter, Depends
from loguru import logger

from app.config import settings


from app.middleware.auth import User, require_admin
# from app.services.query_cache_service import query_cache

router = APIRouter(tags=["admin"])

# Health-check helpers return True when a service responds and False on failure.
async def _ping_postgres() -> bool:
    """Run a lightweight query to check PostgreSQL connectivity."""
    try:
        import psycopg2

        conn = psycopg2.connect(settings.database_url, connect_timeout=2)
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.close()
        conn.close()
        return True
    except Exception as exc:
        logger.debug("Postgres health check failed: {}", exc)
        return False

async def _ping_qdrant() -> bool:
    """Fetch the collections list to check whether Qdrant is reachable."""
    try:
        from qdrant_client import QdrantClient

        client = QdrantClient(url=settings.qdrant_url, timeout=2)
        client.get_collections()
        return True
    except Exception as exc:
        logger.debug("Qdrant health check failed: {}", exc)
        return False

async def _ping_redis() -> bool:
    """Send Redis a PING command to check connectivity."""
    try:
        from upstash_redis import Redis

        redis = Redis(url=settings.upstash_redis_url, token=settings.upstash_redis_token)
        redis.ping()
        return True
    except Exception as exc:
        logger.debug("Redis health check failed: {}", exc)
        return False

async def _ping_openai() -> bool:
    """Request the model list to check the OpenAI API and configured key."""
    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.openai_api_key)
        await client.models.list()
        return True
    except Exception as exc:
        logger.debug("OpenAI health check failed: {}", exc)
        return False

async def _ping_groq() -> bool:
    """Request the model list to check the Groq API and configured key."""
    try:
        from groq.client import GroqClient

        client = GroqClient(api_key=settings.groq_api_key)
        await client.models.list()
        return True
    except Exception as exc:
        logger.debug("Groq health check failed: {}", exc)
        return False

async def _ping_tavily() -> bool:
    """Run a small web-search request; a missing Tavily key is non-fatal."""
    try:
        from app.services.web_search import search_web

        search_web("health check")
        return True
    except ValueError:
        # Tavily key not configured — still "up" if the module loads
        return True
    except Exception as exc:
        logger.debug("Tavily health check failed: {}", exc)
        return False





@router.get("/health")
async def health_check() -> dict[str, Any]:
    """Report individual dependency checks and an overall health status."""
    # gather returns results in the same order as these checks are listed.
    results = await asyncio.gather(
        _ping_postgres(),
        _ping_qdrant(),
        _ping_redis(),
        _ping_openai(),
        _ping_groq(),
        _ping_tavily(),
        # Return unexpected exceptions as values so one failure does not hide others.
        return_exceptions=True,
    )
    # Treat any exception or false result as an unhealthy dependency.
    postgres_ok = bool(results[0]) if not isinstance(results[0], Exception) else False
    qdrant_ok = bool(results[1]) if not isinstance(results[1], Exception) else False
    redis_ok = bool(results[2]) if not isinstance(results[2], Exception) else False
    openai_ok = bool(results[3]) if not isinstance(results[3], Exception) else False
    groq_ok = bool(results[4]) if not isinstance(results[4], Exception) else False
    tavily_ok = bool(results[5]) if not isinstance(results[5], Exception) else False

    all_ok = postgres_ok and qdrant_ok and redis_ok and openai_ok and tavily_ok
    # A partial outage is reported as degraded rather than fully healthy.
    status = "ok" if all_ok else "degraded"

    # These booleans let callers identify which dependency failed.
    return {
        "status": status,
        "qdrant": qdrant_ok,
        "postgres": postgres_ok,
        "redis": redis_ok,
        "openai": openai_ok,
        "tavily": tavily_ok
    }


@router.get("/cache/stats")
async def cache_stats(user: User = Depends(require_admin)) -> dict:
    """Require an admin and return hit/miss/set counts for each cache."""
    raw = query_cache.stats()

    def _tier(name: str) -> dict:
        """Normalize one cache's counters and provide defaults for missing values."""
        return {
            "hits": int(raw.get(name, {}).get("hits", 0)),
            "misses": int(raw.get(name, {}).get("misses", 0)),
            "sets": int(raw.get(name, {}).get("sets", 0)),
            "hit_rate": float(raw.get(name, {}).get("hit_rate", 0.0)),
        }

    # Keep API response labels separate from the cache service's internal names.
    return {
        "embedding": _tier("embedding"),
        "rag": _tier("rag_answer"),
        "sql_gen": _tier("sql_gen"),
        "sql_result": _tier("sql_result"),
        "intent_router": _tier("intent"),
    }



@router.post("/cache/clear")
async def cache_clear(user: User = Depends(require_admin)) -> dict:
    """Require an admin, clear Redis and in-memory caches, and return the result."""
    cleared = query_cache.clear()
    return {"status": "ok", "cleared": cleared}