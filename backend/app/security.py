"""Passwords, tokens and role checks. Every admin route depends on `require_admin`."""
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import AuditLog, User

bearer = HTTPBearer(auto_error=False)
_attempts: dict[str, deque] = defaultdict(deque)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], hashed.encode())


def throttle(key: str, limit: int = 8, window: int = 300) -> None:
    """Small in-memory brake on password guessing."""
    now = time.time()
    hits = _attempts[key]
    while hits and now - hits[0] > window:
        hits.popleft()
    if len(hits) >= limit:
        raise HTTPException(429, "Too many attempts. Wait a few minutes and try again.")
    hits.append(now)


def clear_throttle(key: str) -> None:
    _attempts.pop(key, None)


def create_token(user: User) -> str:
    expires = datetime.now(timezone.utc) + timedelta(hours=get_settings().token_hours)
    claims = {"sub": str(user.id), "ver": user.token_version, "exp": expires}
    return jwt.encode(claims, get_settings().jwt_secret, algorithm="HS256")


def optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User | None:
    if not creds:
        return None
    try:
        payload = jwt.decode(creds.credentials, get_settings().jwt_secret, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
        # Tokens issued before versions existed count as version 0.
        return user if user and payload.get("ver", 0) == user.token_version else None
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def current_user(user: User | None = Depends(optional_user)) -> User:
    if not user:
        raise HTTPException(401, "Please sign in to continue.")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    # The role is read from the database on each request, not trusted from the token.
    if user.role != "admin":
        raise HTTPException(403, "This area is for administrators only.")
    return user


def audit(db: Session, user: User | None, action: str, detail: str = "") -> None:
    db.add(AuditLog(user_id=user.id if user else None, action=action, detail=detail[:500]))
