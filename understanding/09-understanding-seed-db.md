# Understanding `scripts/seed_db.py`

[`scripts/seed_db.py`](../scripts/seed_db.py) initializes a PostgreSQL database for development or demo use. It runs all SQL migration files, adds demo users, commits the changes, and closes the database connection.

## Imports and configuration

- `argparse` creates the command-line interface.
- `os` reads environment variables and builds file paths.
- `random`, `time`, `Path`, `logger`, `psycopg2` are imported but are not used by the current seeding flow.
- `hash_password` creates a bcrypt password hash.

`DATABASE_URL` comes from the `DATABASE_URL` environment variable. It defaults to:

```text
postgresql://postgres:postgres@localhost:5432/nexus_ai
```

`MIGRATIONS_DIR` points to `seed/migrations`, and `DOCS_DIR` points to `seed/docs`. The current file does not use `DOCS_DIR`.

## Demo users

The script stores two demo accounts:

| Username | Password | Admin |
|---|---|---|
| `agent@demo.local` | `agent123` | No |
| `admin@demo.local` | `admin123` | Yes |

The passwords are for demo data and are not stored as plain text. `seed_users()` passes each password to `hash_password()` before inserting it.

## `run_migrations()`

This function:

1. Opens a database cursor.
2. Lists files in `seed/migrations`.
3. Selects filenames ending in `.sql`.
4. Sorts the names alphabetically.
5. Reads and executes each SQL file.
6. Logs each migration filename.
7. Commits all migrations together.
8. Closes the cursor.

Sorting is important. A migration named `001_create_users.sql` runs before `002_...` and `003_...`, although the project currently contains migrations `001` and `003`, with no `002` file in the workspace.

## `seed_users()`

For each demo account, this function:

1. Creates a fresh bcrypt password hash.
2. Inserts the username, hash, and admin flag.
3. Updates the existing row if the username already exists.

The SQL uses `ON CONFLICT (username) DO UPDATE`, so rerunning the script is safe for demo users. It also commits the changes and closes the cursor.

## `main()`

The command's startup flow is:

1. Create the argument parser.
2. Parse command-line arguments.
3. Connect to PostgreSQL.
4. Run migrations.
5. Insert or update demo users.
6. Close the connection.
7. Log that seeding is complete.

The parser has a description but does not define any arguments. Unknown command-line arguments are therefore rejected by `argparse`, even though the script currently accepts no options.

Run it with:

```powershell
uv run python scripts/seed_db.py
```

The Makefile exposes this as:

```powershell
make seed
```
