# Understanding `docker-compose.yml`

[`docker-compose.yml`](../docker-compose.yml) defines all services needed to run this project together with Docker Compose.

## What Docker is

Docker packages an application and its dependencies into a **container**. A container is an isolated process environment that includes the application code and the runtime pieces it needs.

A container is not a complete virtual machine. It shares the host operating system kernel but has an isolated filesystem, process view, network configuration, and resource environment.

The [`Dockerfile`](../Dockerfile) is an instruction list for building the application's container image. Docker Compose is the tool that runs the image together with other containers.

## What Docker Compose is

Docker Compose is a tool for defining and running a group of related containers from one YAML file.

Instead of manually running separate Docker commands for PostgreSQL, Qdrant, and the application, this project describes all three in `docker-compose.yml`. Compose can then:

- Create and start the containers.
- Create an internal network between them.
- Use service names as network hostnames.
- Create or reuse persistent volumes.
- Start services in a defined dependency order.
- Stop or remove the complete application stack.

Common commands run from the project directory include:

```powershell
docker compose up --build
docker compose up -d --build
docker compose ps
docker compose logs app
docker compose down
```

`docker compose down` stops and removes containers and the Compose network. It normally keeps named volumes such as `postgres_data` and `qdrant_data`, so stored database and vector data remain.

## Services in this file

The `services` section defines containers that Compose should manage:

| Service | Purpose |
|---|---|
| `postgres` | PostgreSQL database for application data. |
| `qdrant` | Qdrant vector database for embeddings and retrieval. |
| `app` | The Nexus AI FastAPI application. |

Each service name is also a DNS name inside the Compose network. For example, the app connects to PostgreSQL using `postgres`, not `localhost`, because it is a separate container:

```text
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/nexus_ai
QDRANT_URL=http://qdrant:6333
```

Inside the app container, `postgres` means the PostgreSQL container and `qdrant` means the Qdrant container.

## PostgreSQL service

```yaml
postgres:
  image: postgres:16
```

This service uses a ready-made PostgreSQL 16 container image.

```yaml
environment:
  POSTGRES_USER: postgres
  POSTGRES_PASSWORD: postgres
  POSTGRES_DB: nexus_ai
```

These variables initialize the database:

- User: `postgres`
- Password: `postgres`
- Initial database: `nexus_ai`

These credentials are suitable for local development but should be replaced with secrets for a deployed environment.

```yaml
ports:
  - "5432:5432"
```

The left side is the host port and the right side is the container port. This publishes PostgreSQL on host port `5432`.

```yaml
volumes:
  - postgres_data:/var/lib/postgresql/data
```

The named volume keeps PostgreSQL data after containers are recreated. It prevents database records from disappearing during `docker compose down` and normal container restarts.

The health check runs:

```yaml
test: ["CMD-SHELL", "pg_isready -U postgres"]
interval: 5s
timeout: 5s
retries: 5
```

Compose repeatedly checks whether PostgreSQL is ready to accept connections. The app waits for this check to succeed rather than starting immediately after the PostgreSQL container process begins.

## Qdrant service

```yaml
qdrant:
  image: qdrant/qdrant:v1.17.0
```

This service runs a Qdrant vector database using the specified container image.

```yaml
ports:
  - "6333:6333"
  - "6334:6334"
```

- `6333` is used for the HTTP API.
- `6334` is used for the gRPC API.

The named volume:

```yaml
- qdrant_data:/qdrant/storage
```

stores Qdrant collections and vector data across container recreation.

## Application service

```yaml
app:
  build:
    context: .
    dockerfile: Dockerfile
```

Compose builds the application image using the project directory as build context and [`Dockerfile`](../Dockerfile) as the instructions.

```yaml
ports:
  - "8000:8000"
```

This publishes the FastAPI server on host port `8000`. The application inside the container listens on port `8000`, and Docker forwards host traffic to that port.

```yaml
environment:
  - PYTHONPATH=/app
```

This makes `/app` the module search root for Python imports such as `app.main`.

The Compose file passes the following internal or external settings:

- `DATABASE_URL` uses the `postgres` service.
- `QDRANT_URL` uses the `qdrant` service.
- Redis URL and token come from host environment variables.
- OpenAI and Tavily API keys come from host environment variables.
- JWT secret comes from host environment variables.
- Reflection settings use host values or Compose defaults.

For example:

```yaml
- REFLECTION_MIN_SCORE=${REFLECTION_MIN_SCORE:-0.85}
```

Compose uses `REFLECTION_MIN_SCORE` from the host `.env` or shell if it exists. Otherwise, it uses `0.85`.

## `depends_on`

```yaml
depends_on:
  postgres:
    condition: service_healthy
  qdrant:
    condition: service_started
```

This controls container startup order:

- Do not start the app until PostgreSQL passes its health check.
- Start Qdrant before the app, but do not wait for a separate Qdrant health check.

`depends_on` controls startup order. It does not continuously ensure that PostgreSQL or Qdrant is available during runtime.

## Bind mounts

```yaml
volumes:
  - ./app:/app/app
  - ./scripts:/app/scripts
  - ./seed:/app/seed
```

These are bind mounts. Compose maps directories from the host directly into the container:

- Source changes under `app` appear in the container.
- Source changes under `scripts` appear in the container.
- Migration and seed files under `seed` appear in the container.

Bind mounts are convenient for development. They are different from named volumes:

- `./app:/app/app` links host files to container files.
- `postgres_data:/var/lib/postgresql/data` stores PostgreSQL data in a Docker-managed volume.

The bind mounts can be absent or behave differently on systems with stricter container file permissions.

## `command`

```yaml
command: ["python", "scripts/serve.py"]
```

This overrides the Dockerfile's default `CMD`. Compose starts the application with the Uvicorn entry point in [`scripts/serve.py`](../scripts/serve.py).

## Named volumes

At the end of the file:

```yaml
volumes:
  postgres_data:
  qdrant_data:
```

This declares the two Docker-managed named volumes referenced by the PostgreSQL and Qdrant services.

## Startup flow

1. Docker Compose reads environment variables and service definitions.
2. It creates or reuses the Compose network and named volumes.
3. It starts PostgreSQL and begins its health checks.
4. It starts Qdrant.
5. Once PostgreSQL is healthy, Compose starts the app container.
6. Docker mounts the local source directories into the app container.
7. The app runs `scripts/serve.py`.
8. FastAPI becomes available at `http://localhost:8000`.
