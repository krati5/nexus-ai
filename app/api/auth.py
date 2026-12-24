"""Registration and login API routes."""

import psycopg2
from fastapi import APIRouter, HTTPException, Request, status

from app.config import settings
from app.middleware.auth import create_access_token, hash_password, verify_password
from app.middleware.rate_limiter import is_allowed_ip


# app/main.py also mounts this router at /auth, so these route paths currently
# produce full paths with /auth/auth.
router = APIRouter(tags=["auth"])

def _get_db_conn():
    """Open a PostgreSQL connection using the configured database URL."""
    return psycopg2.connect(settings.database_url)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(request: Request, body: dict) -> dict:
    """Create an account, store its password hash, and return an access token."""
    # Limit registration attempts by the client's IP address.
    client_ip = request.client.host if request.client else "unknown"
    allowed, _, _ = is_allowed_ip(
        client_ip,
        "/register",
        limit=settings.auth_register_rate_limit_per_hour,
        window_seconds=3600,
    )
    if not allowed:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # Require both fields before doing password hashing or database work.
    username = body.get("username")
    password = body.get("password")
    if not username or not password:
        raise HTTPException(status_code=400, detail="username and password required")

    # Store only a one-way password hash, never the submitted password.
    password_hash = hash_password(password)
    conn = _get_db_conn()
    cur = conn.cursor()
    try:
        # Parameterized SQL keeps user input separate from the query text.
        cur.execute(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s) RETURNING id",
            (username, password_hash),
        )
        conn.commit()
    except psycopg2.errors.UniqueViolation:
        # A duplicate username violates the users table's uniqueness constraint.
        conn.rollback()
        raise HTTPException(status_code=409, detail="User already exists") from None
    finally:
        # Release database resources on success and on handled or unhandled errors.
        cur.close()
        conn.close()

    # New registrations receive a regular (non-admin) access token.
    token = create_access_token(username)
    return {"token": token}


@router.post("/login")
async def login(request: Request, body: dict) -> dict:
    """Verify credentials and return an access token for the account."""
    # Limit repeated login attempts by the client's IP address.
    client_ip = request.client.host if request.client else "unknown"
    allowed, _, _ = is_allowed_ip(
        client_ip,
        "/auth/login",
        limit=settings.auth_login_rate_limit_per_min,
        window_seconds=60,
    )
    if not allowed:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # Reject incomplete credentials before querying the database.
    username = body.get("username")
    password = body.get("password")
    if not username or not password:
        raise HTTPException(status_code=400, detail="username and password required")

    conn = _get_db_conn()
    cur = conn.cursor()
    # Fetch the password hash and admin flag; never retrieve a plaintext password.
    cur.execute(
        "SELECT password_hash, is_admin FROM users WHERE username = %s",
        (username,),
    )
    row = cur.fetchone()
    cur.close()
    conn.close()

    # Use one error for both cases so the response does not reveal whether the
    # username exists.
    if row is None or not verify_password(password, row[0]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Preserve the account's admin role in the signed token.
    token = create_access_token(username, is_admin=bool(row[1]))
    return {"token": token}
