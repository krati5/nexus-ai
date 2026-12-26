# Understanding `app/middleware/auth.py`

[`app/middleware/auth.py`](../app/middleware/auth.py) contains password helpers and FastAPI dependencies for authenticating users with JSON Web Tokens (JWTs).

## Main pieces

### `User`

`User` is a Pydantic model for the identity information read from a token:

- `username`: the user's name.
- `is_admin`: whether the token says the user is an administrator; defaults to `False`.

### Password helpers

- `hash_password(password)` turns a plain password into a bcrypt hash. Bcrypt generates a salt, so identical passwords can have different hashes. The code uses 12 bcrypt work rounds.
- `verify_password(plain_password, hashed_password)` checks whether a supplied password matches the stored hash. It returns `True` or `False`; it does not return the password.

Typical use is to store the hash at account creation and later call `verify_password()` during login. The raw password should not be stored.

### `create_access_token()`

This function creates a signed JWT using the HS256 algorithm. The token payload contains:

| Claim | Meaning |
|---|---|
| `sub` | The username (the token's subject) |
| `exp` | When the token expires |
| `iat` | When the token was created |
| `is_admin` | Whether the token grants admin status |

If no expiration is provided, the function uses `settings.jwt_expiration_minutes`, converted to seconds. The token is signed with `settings.jwt_secret`.

**Current code issue:** the function only assigns the `expire` variable when `expires_delta_seconds` is `None`. Passing a custom expiration value therefore causes an error when the payload is built. The default-expiration path does assign it. This guide describes the existing behavior; it does not change it.

### `get_current_user()`

This is a FastAPI dependency that reads the HTTP `Authorization: Bearer <token>` header using `HTTPBearer`.

It decodes the token with the configured secret and accepts only HS256 tokens. Decoding also checks the signature and expiration. If valid, the function builds and returns a `User`.

Authentication failures become HTTP `401 Unauthorized` responses:

- Expired token: `"Token has expired"`.
- Invalid token or missing/invalid username claim: `"Invalid authentication token"`.

### `require_admin()`

This dependency first calls `get_current_user()` and then checks `user.is_admin`:

- Admin user: returns the `User`.
- Non-admin user: raises HTTP `403 Forbidden`.
- Missing or invalid token: authentication fails earlier with HTTP `401`.

An endpoint can require an admin by declaring the dependency:

```python
@router.get("/admin-only")
def admin_only(user: User = Depends(require_admin)):
    return {"username": user.username}
```

The endpoint does not need to use `user`; FastAPI still runs the dependency to enforce authentication and authorization.

## Request flow

1. The client sends a bearer token in the `Authorization` header.
2. `HTTPBearer` extracts the token.
3. `get_current_user()` validates the token and creates a `User`.
4. `require_admin()` optionally checks the admin flag.
5. FastAPI runs the endpoint only after its dependencies succeed.

## Important distinction

Authentication answers “Who are you?” and is handled by `get_current_user()`. Authorization answers “Are you allowed to do this?” and the admin-specific check is handled by `require_admin()`.
