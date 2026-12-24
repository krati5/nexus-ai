"""Password utilities and JWT-based authentication dependencies."""

import datetime

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel



from app.config import settings

# Parse the Authorization: Bearer <token> header for protected endpoints.
security = HTTPBearer()

class User(BaseModel):
    """Identity and admin status decoded from an access token."""

    username: str
    is_admin: bool = False


def hash_password(password: str) -> str:
    """Return a bcrypt hash using a fresh salt and 12 work rounds."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")



def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a plain password against its stored bcrypt hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))




def create_access_token(
    username: str,
    expires_delta_seconds: int | None = None,
    is_admin: bool = False,
) -> str:
    """Encode a signed HS256 token with username, expiry, and admin claims.

    The default expiry comes from settings. Currently, `expire` is only set
    when `expires_delta_seconds` is None; passing a custom value will fail.
    """
    if expires_delta_seconds is None:
        # Convert the configured lifetime from minutes to seconds.
        expires_delta_seconds = settings.jwt_expiration_minutes * 60
        expire = datetime.datetime.now(datetime.UTC) + datetime.timedelta(
            seconds=expires_delta_seconds
        )
    else:
        expire = datetime.datetime.now(datetime.UTC) + datetime.timedelta(
            seconds=expires_delta_seconds
        )

    # JWT claims: subject (username), expiration, issue time, and admin flag.
    payload = {
        "sub": username,
        "exp": expire,
        "iat": datetime.datetime.now(datetime.UTC),
        "is_admin": is_admin,
    }

    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> User:
    """Validate a bearer token and turn its claims into a User."""
    try:
        # Decode verifies the signature and checks the token's expiration.
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=["HS256"],
        )
        username = payload.get("sub")
        if not isinstance(username, str) or username is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token",
            )
        is_admin: bool = payload.get("is_admin", False)
        return User(username=username, is_admin=is_admin)
    except jwt.ExpiredSignatureError:
        # Give clients a specific response when the token has expired.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        ) from None
    except jwt.InvalidTokenError:
        # Catch all other JWT decoding errors and return a generic 401.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        ) from None


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Allow the request only if the authenticated user is an admin."""
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return user