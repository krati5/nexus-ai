# Understanding `app/main.py`

`app/main.py` is the entry point for the Nexus AI FastAPI application. It creates the application object, loads settings, adds middleware, and registers API routers.

When the Makefile runs:

```makefile
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Uvicorn imports the `app` object from `app/main.py`.

## Imports

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.api import admin, auth, query
```

- `FastAPI` creates the web application.
- `CORSMiddleware` controls browser access from other origins.
- `get_settings()` loads cached application configuration.
- `admin`, `auth`, and `query` are API modules that provide route handlers.

## Loading settings

```python
settings = get_settings()
```

This calls the cached settings function from `app/config.py`.

Common settings used here include:

```python
settings.app_name
settings.debug
```

The settings object also contains API keys, database URLs, model names, cache settings, and security configuration.

## Creating the application

```python
app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="0.1.0",
)
```

This creates the FastAPI application.

- `title` appears in API documentation.
- `debug` enables debug behavior.
- `version` appears as the API version.
- The TODO in the source indicates that `version="0.1.0"` should be updated for releases.

The generated documentation is normally available at:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## CORS middleware

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

CORS is a browser security mechanism. This middleware decides which external websites can call the API.

- `allow_origins=["*"]` allows requests from every origin.
- `allow_credentials=True` allows cookies or authorization credentials.
- `allow_methods=["*"]` allows all HTTP methods.
- `allow_headers=["*"]` allows all request headers.

Using `allow_origins=["*"]` with credentials is not recommended for production. A safer configuration uses an explicit frontend origin:

```python
allow_origins=[
    "http://localhost:8501",
    "https://your-production-domain.com",
]
```

## Registering routers

```python
app.include_router(admin.router, prefix="/admin")
app.include_router(auth.router, prefix="/auth")
app.include_router(query.router, prefix="/query")
```

Each imported module exposes a FastAPI `APIRouter`. Prefixes are added to every route in that module.

For example:

| Router | Prefix | Example route |
|---|---|---|
| `admin.router` | `/admin` | `/admin/...` |
| `auth.router` | `/auth` | `/auth/...` |
| `query.router` | `/query` | `/query/...` |

A route may therefore be defined in `app/api/auth.py` as:

```python
@router.post("/login")
async def login():
    ...
```

and become available at:

```text
POST /auth/login
```

## API package requirements

The `app/api` package must expose `admin`, `auth`, and `query` modules or attributes. For example:

```text
app/
    api/
        __init__.py
        admin.py
        auth.py
        query.py
```

Each module must define a router:

```python
from fastapi import APIRouter

router = APIRouter()
```

## Application startup flow

1. Uvicorn imports `app.main`.
2. `get_settings()` loads and caches configuration.
3. FastAPI creates the `app` object.
4. CORS middleware is added.
5. Admin, authentication, and query routers are registered.
6. Uvicorn listens on the configured host and port.

## Running the application

From the project root:

```powershell
make api
```

or:

```powershell
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

After startup, open:

```text
http://localhost:8000/docs
```
