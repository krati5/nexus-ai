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

## What `host="0.0.0.0"` means

The host value controls **which network interfaces Uvicorn listens on**.

An IPv4 machine commonly has several interfaces:

```text
127.0.0.1  - local loopback interface
LAN IP      - connection used by the local network
Container IP - connection inside a container
```

`0.0.0.0` is a special binding address that means “listen on every available IPv4 interface.” It does not mean that Uvicorn sends traffic to that address and is not normally used as a browser URL.

For example:

```python
uvicorn.run("app.main:app", host="0.0.0.0", port=8000)
```

allows the server to accept a connection arriving through a loopback, LAN, or container interface if that interface and its networking rules permit the connection.

### How access differs

| Host setting | Typical access |
|---|---|
| `host="127.0.0.1"` | Only the current machine |
| `host="localhost"` | Usually only the current machine |
| `host="0.0.0.0"` | All available IPv4 interfaces |

After starting the server, local users can commonly open:

```text
http://localhost:8000
http://127.0.0.1:8000
```

Another computer on the same network can use the server host's LAN address:

```text
http://192.168.1.25:8000
```

The exact LAN address varies by network.

### Why it is used by Docker

Inside a container, the application needs to accept requests from outside the container. Binding to `0.0.0.0` allows Docker to forward a host port to the container port:

```text
host port 8000 -> container port 8000
```

This project maps the container port with `EXPOSE 8000` and starts the server on `0.0.0.0:8000`. `EXPOSE` documents the container port but does not publish it. A Docker run command or Compose configuration must publish or map it separately.

### Security consideration

Binding to `0.0.0.0` makes the server eligible to receive traffic through every available IPv4 interface. A firewall or network policy may still block that traffic.

For a public or production deployment, it is still good practice to:

- Put Uvicorn behind HTTPS through a reverse proxy or load balancer.
- Apply authentication and authorization to protected endpoints.
- Limit exposed ports with firewall rules.
- Use container and network policies.
- Never expose a database or internal administration interface simply because the application can listen on `0.0.0.0`.

## How it runs

Start it directly with:

```powershell
uv run python scripts/serve.py
```

The Docker container also uses this script as its default command. Uvicorn loads `app/main.py`, creates the FastAPI application, registers the routers, and begins accepting HTTP requests at port 8000.

The `__name__ == "__main__"` guard ensures that Uvicorn starts only when this file is executed, not merely imported.
