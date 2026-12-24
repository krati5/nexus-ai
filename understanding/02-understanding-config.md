# Understanding the Nexus AI Configuration

## Purpose of `app/config.py`

`app/config.py` centralizes application configuration using Pydantic Settings. It loads values from operating-system environment variables and a `.env` file, validates their types, and provides defaults.

The file is especially useful for keeping API keys, database addresses, cache limits, security thresholds, model names, and feature flags outside Python source code.

```python
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
```

- `lru_cache` caches the result of `get_settings()`.
- `BaseSettings` loads settings from `.env` and environment variables.
- `SettingsConfigDict` defines Pydantic Settings configuration.

## The `Settings` class

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )
```

`Settings` defines every configuration field and its default value.

For example:

```python
llm_model_answer: str = "gpt-4o"
```

Pydantic maps this field to `LLM_MODEL_ANSWER` from the environment by default. The value is used as follows:

- If `LLM_MODEL_ANSWER` exists in `.env` or the operating-system environment, that value is used.
- If it is absent, `"gpt-4o"` is used.
- Pydantic also validates it as a string.

The same rule applies to numeric values:

```python
jwt_expiration_minutes: int = 60
```

An environment value such as `JWT_EXPIRATION_MINUTES=60` is converted to an integer.

### Example field groups

The current configuration includes:

- LLM providers and model names:
  `openai_api_key`, `llm_model_answer`, `llm_model_grader`, and `embedding_model`.
- Vector database settings:
  `qdrant_url` and `qdrant_collection`.
- PostgreSQL:
  `database_url`.
- Redis and cache TTL values:
  `upstash_redis_url`, `upstash_redis_token`, and cache TTL fields.
- Storage and AWS settings:
  `storage_backend`, `s3_cache_bucket`, and `aws_region`.
- Authentication:
  `tavily_api_key`, `jwt_secret`, and rate-limit fields.
- Token and security limits:
  `max_input_tokens`, `prompt_injection_threshold`, and toxicity thresholds.
- Search and retrieval features:
  `hyde_enabled_by_default`, `hybrid_search_enabled`, reranker settings, CRAG settings, and reflection settings.
- Text-to-SQL:
  `vanna_model`, `vanna_temperature`, and `vanna_seed`.
- Logging:
  `log_json` and `log_level`.

## Why defaults are defined

Defaults and `.env` values serve different purposes:

```python
openai_api_key: str = ""
```

The default means the application can start when no key is configured, but it does not mean the feature is usable. For production, secrets should usually be required rather than empty:

```python
openai_api_key: str
```

This makes startup fail if `OPENAI_API_KEY` is missing.

Defaults are useful for non-secret behavior that can remain consistent across environments:

```python
llm_model_answer: str = "gpt-4o"
hybrid_search_enabled: bool = True
log_level: str = "INFO"
```

`.env.example` shows which values users should provide or customize in their local `.env` file.

## `model_config` explanation

```python
model_config = SettingsConfigDict(
    env_file=".env",
    env_file_encoding="utf-8",
)
```

- `env_file=".env"` tells Pydantic to read configuration from a file named `.env`.
- `env_file_encoding="utf-8"` reads the file using UTF-8 encoding.

For example:

```env
OPENAI_API_KEY=your_key_here
```

is loaded into:

```python
settings.openai_api_key
```

Environment variables from the operating system normally take priority over matching values in `.env`.

## Why `@lru_cache` is used

```python
@lru_cache
def get_settings() -> Settings:
    return Settings()
```

`@lru_cache` means that the function remembers its result.

- The first call creates `Settings()`.
- Later calls reuse the same `Settings` instance.
- `Settings()` is not recreated every time.

For example:

```python
settings = get_settings()
```

This is useful because settings are configuration, not state that normally changes after startup.

For tests or configuration reloads:

```python
get_settings.cache_clear()
```

This clears the cached settings so the next call creates a fresh instance.

## `settings = Settings()` versus `get_settings()`

### Module-level settings

```python
settings = Settings()
```

This creates settings immediately when `config.py` is imported.

### Cached function

```python
@lru_cache
def get_settings() -> Settings:
    return Settings()
```

This creates settings the first time `get_settings()` is called.

For a FastAPI application, `get_settings()` is usually better because it is:

- Lazy.
- Shared through caching.
- Easy to override in tests.
- Easy to use with FastAPI dependency injection.

```python
from fastapi import Depends

from app.config import Settings, get_settings


@app.get("/example")
def example(settings: Settings = Depends(get_settings)):
    return {"model": settings.llm_model_answer}
```

A module-level `settings = Settings()` is valid for a small application and is simpler. The cached function is a better default for production-style FastAPI applications.


### Why is caching used for `Settings()`?

`Settings()` can read `.env`, validate values, and instantiate configuration objects. Caching ensures this work happens only once:

```python
@lru_cache
def get_settings() -> Settings:
    return Settings()
```

The settings object is reused until `get_settings.cache_clear()` is called.

### Why are certain values repeated between `.env` and `Settings`?

They are not copies. `Settings` declares fields and defaults:

```python
llm_model_answer: str = "gpt-4o"
```

The `.env` file provides a deployment-specific value:

```env
LLM_MODEL_ANSWER=gpt-4o-mini
```

The environment value overrides the default. If the variable is absent, the default is used.

### What does `SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")` do?

It configures Pydantic Settings:

- `.env` is the settings file.
- The file is decoded as UTF-8.

Operating-system environment variables can override values from `.env`.

## Important naming and security notes

- Pydantic field names in this file use Python-style names, such as `embedding_model`.
- Environment variables are conventionally uppercase, such as `EMBEDDINGS_MODEL`.
- Pydantic matches many names case-insensitively by default, but exact naming can still matter for custom or non-default layouts.
- The `.env` file must never be committed.
- Rotate API keys and tokens that have already been exposed.
- Use required settings with no secret defaults for production services.
