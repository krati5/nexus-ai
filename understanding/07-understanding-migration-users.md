# Understanding `seed/migrations/001_create_users.sql`

[`seed/migrations/001_create_users.sql`](../seed/migrations/001_create_users.sql) creates the database table used to store application users.

## Table: `users`

```sql
CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    username      VARCHAR(64) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    is_admin      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

| Column | Purpose |
|---|---|
| `id` | Automatically generated numeric primary key. |
| `username` | Unique, required display/login name with a maximum length of 64 characters. |
| `password_hash` | Required bcrypt password hash; this table is not intended to store a plain password. |
| `is_admin` | Required boolean that marks an account as an administrator; defaults to `FALSE`. |
| `created_at` | Timestamp set automatically when a user row is created. |

## Idempotency

`IF NOT EXISTS` means rerunning the migration will not fail if the `users` table already exists. It does not update an existing table if that table has different columns or constraints.

The `UNIQUE` constraint on `username` is used by the registration route to detect duplicate accounts. The seed script also uses this constraint with `ON CONFLICT (username)`.
