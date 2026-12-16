import json
from datetime import UTC, datetime, timedelta
from typing import Annotated

import time
import uuid

import redis

from app.core.config import REDIS_URL
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.access_control import User, load_users
from app.core.config import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, JWT_SECRET, USERS_PATH

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("dummy-password")  # keeps timing similar for unknown users
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

USERS = load_users(USERS_PATH)

redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)


def revoke_token(claims: dict) -> None:
    # Keep the revocation entry only until the token would expire anyway
    ttl = int(claims["exp"] - time.time())
    if ttl > 0:
        redis_client.set(f"revoked:{claims['jti']}", "1", ex=ttl)


def is_revoked(jti: str | None) -> bool:
    return jti is not None and redis_client.exists(f"revoked:{jti}") == 1


def _load_password_hashes(path: str) -> dict[str, str]:
    with open(path) as f:
        return {u["username"]: password_hash.hash(u["password"]) for u in json.load(f)}


PASSWORD_HASHES = _load_password_hashes(USERS_PATH)


def authenticate(username: str, password: str) -> User | None:
    hashed = PASSWORD_HASHES.get(username)
    if hashed is None:
        password_hash.verify(password, DUMMY_HASH)
        return None
    if not password_hash.verify(password, hashed):
        return None
    return USERS[username]


def create_access_token(user: User) -> str:
    payload = {
        "sub": user.username,
        "role": user.role,
        "matters": sorted(user.matters),
        "exp": datetime.now(UTC) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
    except InvalidTokenError:
        raise credentials_exception
    if not all(k in claims for k in ("sub", "role", "matters")):
        raise credentials_exception
    if is_revoked(claims.get("jti")):
        raise credentials_exception
    return User(
        username=claims["sub"],
        role=claims["role"],
        matters=frozenset(claims["matters"]),
    )