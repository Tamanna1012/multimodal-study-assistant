"""Passwords, login tokens, and finding out who is making a request."""

import time
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.errors import AppError
from app.models import User

ALGORITHM = "HS256"
MAX_FAILURES = 5
FAILURE_WINDOW = 15 * 60  # seconds

# Uses 19 MB per login instead of the default 64 MB, because the free server is small.
password_hash = PasswordHash((Argon2Hasher(time_cost=2, memory_cost=19_456, parallelism=1),))

# Checked when an email is unknown, so both cases take the same time.
UNKNOWN_USER_HASH = password_hash.hash("no user has this password")

# Recent wrong passwords for each email. Kept in memory, so a restart clears it.
failures: dict[str, list[float]] = {}

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def check_login(user: User | None, email: str, password: str) -> None:
    """Raise an error unless the password is right. Slows down password guessing."""
    now = time.time()
    for key in list(failures):
        failures[key] = [moment for moment in failures[key] if now - moment < FAILURE_WINDOW]
        if not failures[key]:
            del failures[key]
    if len(failures.get(email, [])) >= MAX_FAILURES:
        raise AppError(429, "Too many wrong passwords. Please wait 15 minutes and try again.")

    stored = user.password_hash if user else UNKNOWN_USER_HASH
    if not password_hash.verify(password, stored) or user is None:
        failures.setdefault(email, []).append(now)
        raise AppError(401, "Wrong email or password.")
    failures.pop(email, None)


def create_token(user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(hours=settings.login_hours)
    return jwt.encode({"sub": str(user_id), "exp": expires}, settings.jwt_secret, ALGORITHM)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None:
        raise AppError(401, "Please log in.")
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        user = db.get(User, int(claims["sub"]))
    except (jwt.InvalidTokenError, ValueError) as error:
        raise AppError(401, "Your login has ended. Please log in again.") from error
    if user is None:
        raise AppError(401, "Please log in.")
    return user


def get_current_user_id(user: Annotated[User, Depends(get_current_user)]) -> int:
    return user.id
