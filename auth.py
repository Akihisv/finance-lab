"""Authentication and role-based access control (C.2).

- Passwords are hashed with bcrypt (never stored in cleartext).
- Login returns a signed JWT valid for 15 minutes.
- Every route except /login requires a valid token (401 otherwise).
- Each route declares the minimum role required (403 if insufficient).
"""
import os
import secrets
import time

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# The signing secret must NOT live in the code (C.3 will move it to .env).
# For now, generate a long random one and persist it in a non-versioned file.
_SECRET_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".jwt_secret")
if os.path.exists(_SECRET_FILE):
    JWT_SECRET = open(_SECRET_FILE).read().strip()
else:
    JWT_SECRET = secrets.token_hex(32)
    with open(_SECRET_FILE, "w") as f:
        f.write(JWT_SECRET)

JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_MINUTES = 15

# ---------- Password hashing ----------


def hash_password(plaintext: str) -> str:
    """Hash a password with bcrypt (salt generated internally)."""
    return bcrypt.hashpw(plaintext.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plaintext: str, hashed: str) -> bool:
    """Check a plaintext password against a bcrypt hash."""
    return bcrypt.checkpw(plaintext.encode("utf-8"), hashed.encode("utf-8"))


# ---------- JWT ----------


def create_token(user_id: int, login: str, role: str) -> str:
    """Create a signed JWT with a 15-minute expiration."""
    payload = {
        "sub": str(user_id),
        "login": login,
        "role": role,
        "exp": int(time.time()) + JWT_EXPIRATION_MINUTES * 60,
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    # PyJWT renvoie des bytes sur certaines versions, un str sur d'autres.
    return token.decode("utf-8") if isinstance(token, bytes) else token


def decode_token(token: str) -> dict:
    """Decode and verify a JWT. Raises on invalid/expired tokens."""
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])


# ---------- FastAPI dependency ----------

bearer = HTTPBearer(auto_error=False)

ROLE_RANK = {"lecteur": 1, "gestionnaire": 2, "admin": 3}


def require_role(minimum: str):
    """Return a FastAPI dependency that enforces a minimum role.

    Usage on a route:
        @app.get("/clients", dependencies=[Depends(require_role("lecteur"))])

    The dependency:
    - 401 if the token is missing, malformed, or expired.
    - 403 if the token's role is lower than `minimum`.
    - Otherwise, return the decoded token (so the route can use `role`).
    """

    def _check(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
        if credentials is None:
            raise HTTPException(status_code=401, detail="Token manquant")
        try:
            payload = decode_token(credentials.credentials)
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expirÃ©")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Token invalide")

        role = payload.get("role")
        if role not in ROLE_RANK or ROLE_RANK[role] < ROLE_RANK[minimum]:
            raise HTTPException(status_code=403, detail="Droits insuffisants")
        return payload

    return _check


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    """Decode the token without enforcing a role (for /login response, etc.)."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Token manquant")
    try:
        return decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expirÃ©")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token invalide")

