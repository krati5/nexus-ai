# Understanding `scripts/serve.py`

[`scripts/serve.py`](../scripts/serve.py) is the small Python entry point used to start the Nexus AI FastAPI server with Uvicorn.

## What it does

The script imports Uvicorn and, only when run directly, calls:

```python
uvicorn.run(
    "app.main:app",
    host="0.0.0.0",
    port=8000,
    workers=1,
    log_config=None,
)
```

The first argument uses Uvicorn's import-string format:

- `app.main` is the Python module.
- `app` is the FastAPI application object in that module.

## Command options

| Option | Meaning |
|---|---|
| `host="0.0.0.0"` | Listen on every available network interface. |
| `port=8000` | Expose the HTTP server on port 8000. |
| `workers=1` | Run one Uvicorn server process. |
| `log_config=None` | Let Uvicorn keep the application's existing logging configuration instead of applying its default logging setup. |

The script does not enable Uvicorn's `reload=True` option. It therefore does not restart automatically when source files change. The Makefile's `make api` command uses a separate Uvicorn command with `--reload`.

## How it runs

Start it directly with:

```powershell
uv run python scripts/serve.py
```

The Docker container also uses this script as its default command. Uvicorn loads `app/main.py`, creates the FastAPI application, registers the routers, and begins accepting HTTP requests at port 8000.

The `__name__ == "__main__"` guard ensures that Uvicorn starts only when this file is executed, not merely imported.
