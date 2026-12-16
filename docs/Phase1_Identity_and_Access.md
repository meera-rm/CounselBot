# Phase 1: Identity and Access

## Goal

Build the identity and access core for CounselBot, before any document ingestion:

- Users log in with a username and password and receive a signed token.
- Every protected request is checked against that token.
- A single access rule decides which documents a user may see, by role and by matter.

Phase 1 covers login, token checks, the `/me` and `/collections/{role}` routes, and the access rule with tests. It does not cover ingestion, vector search, chat, the frontend, refresh tokens, logout, or registration.

## Status

- Login, `/me`, `/collections/{role}`, and `/health` work from Swagger, curl, and tests.
- 20 pytest tests pass: 11 for the access rule and 9 for the routes.
- Open items are listed at the end.

## Access rule

A chunk or row is visible only when all three checks pass. The default is deny.

1. The collection allows the user's role (`COLLECTION_ROLES`, from the brief).
2. The document's `access_roles` includes the user's role.
3. The matter is `NONE`, the user has `*`, or the matter is in the user's list.

Collection-to-role table:

| Collection | Roles |
|---|---|
| general | all five roles |
| contracts | corporate_counsel, paralegal, general_counsel |
| litigation | litigation_counsel, general_counsel |
| compliance | compliance_officer, general_counsel |
| ip | corporate_counsel, litigation_counsel, general_counsel |

Expected visible documents per user (sweep over the 19 manifest documents, checked by hand against the manifest and by `is_visible`):

| User | Role | Documents visible | By collection |
|---|---|---|---|
| gc.sharma | general_counsel | 19 | general 4, contracts 4, litigation 4, compliance 4, ip 3 |
| adv.rao | corporate_counsel | 10 | general 4, contracts 4, ip 2 |
| adv.nair | corporate_counsel | 9 | general 4, contracts 3, ip 2 |
| adv.khan | litigation_counsel | 11 | general 4, litigation 4, ip 3 |
| adv.iyer | litigation_counsel | 10 | general 4, litigation 3, ip 3 |
| comp.deshpande | compliance_officer | 8 | general 4, compliance 4 |
| comp.bose | compliance_officer | 7 | general 4, compliance 3 |
| para.sneha | paralegal | 7 | general 4, contracts 3 |

The Falcon memo is the clearest single check: `adv.rao` sees it (True); `adv.nair` does not, because MTR-017 is not his matter (False); `para.sneha` does not, because the paralegal role is missing from the memo's `access_roles` even though she is assigned to MTR-017 (False).

These counts are the reference for the Phase 3 Qdrant filter test. The Qdrant query must return the same counts for every user.

## Files

Project root is `CounselBot_Assignment/`. Backend code is in `backend/`.

| File | Purpose |
|---|---|
| `backend/app/core/config.py` | Paths to the dataset files, and the JWT settings read from `.env` |
| `backend/app/access_control.py` | The `User` type, user loading, the role-to-collection table, and the access rule |
| `backend/app/auth.py` | Password checking, token creation, and the dependency that reads the current user from a token |
| `backend/app/schemas.py` | `TokenResponse` model for the login response |
| `backend/app/routes/auth.py` | `POST /login` |
| `backend/app/routes/users.py` | `GET /me` and `GET /collections/{role}` |
| `backend/app/main.py` | Creates the FastAPI app, includes both routers, and defines `GET /health` |
| `backend/tests/test_access_controls.py` | Tests for the access rule and per-user document counts |
| `backend/tests/test_auth_routes.py` | Tests for login, token checks, `/me`, and `/collections/{role}` |
| `pyproject.toml` (root) | Dependencies, Python version, and pytest settings |
| `backend/.env` | `JWT_SECRET` (git-ignored, never committed) |
| `veridian_legal_dataset/users_seed.json` | Seed users, with plain-text demo passwords |
| `veridian_legal_dataset/manifest.json` | The 19 documents, each with its collection, access roles, and matter |

## Code

### `backend/app/core/config.py`

```python
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[3]
USERS_PATH = PROJECT_ROOT / "veridian_legal_dataset" / "users_seed.json"
MANIFEST_PATH = PROJECT_ROOT / "veridian_legal_dataset" / "manifest.json"

JWT_SECRET = os.environ["JWT_SECRET"]
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
```

### `backend/app/access_control.py`

```python
import json
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

COLLECTION_ROLES = {
    "general": {"general_counsel", "corporate_counsel", "litigation_counsel",
                "compliance_officer", "paralegal"},
    "contracts": {"corporate_counsel", "paralegal", "general_counsel"},
    "litigation": {"litigation_counsel", "general_counsel"},
    "compliance": {"compliance_officer", "general_counsel"},
    "ip": {"corporate_counsel", "litigation_counsel", "general_counsel"},
}


@dataclass(frozen=True)
class User:
    username: str
    role: str
    matters: frozenset[str]


def load_users(path: str | Path) -> dict[str, User]:
    with open(path) as f:
        return {u["username"]: User(u["username"], u["role"], frozenset(u["matters"]))
                for u in json.load(f)}


def is_visible(user: User, collection: str, access_roles: Collection[str], matter_id: str) -> bool:
    # Check 1: the collection allows this role
    if user.role not in COLLECTION_ROLES.get(collection, set()):
        return False
    # Check 2: this document's own access_roles list includes the role
    if user.role not in access_roles:
        return False
    # Check 3: the matter is unrestricted, assigned, or the user has "*"
    return matter_id == "NONE" or "*" in user.matters or matter_id in user.matters
```

### `backend/app/auth.py`

```python
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated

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
    return User(
        username=claims["sub"],
        role=claims["role"],
        matters=frozenset(claims["matters"]),
    )
```

### `backend/app/routes/auth.py`

```python
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.auth import authenticate, create_access_token
from app.schemas import TokenResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> TokenResponse:
    user = authenticate(form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    logger.info(f"User logged in: {user.username}")
    return TokenResponse(access_token=create_access_token(user), token_type="bearer")
```

### `backend/app/routes/users.py`

```python
from typing import Annotated

from fastapi import APIRouter, Depends

from app.access_control import COLLECTION_ROLES, User
from app.auth import get_current_user

router = APIRouter()


@router.get("/me")
def me(user: Annotated[User, Depends(get_current_user)]) -> dict:
    return {
        "username": user.username,
        "role": user.role,
        "matters": sorted(user.matters),
        "collections": sorted(c for c, roles in COLLECTION_ROLES.items() if user.role in roles),
    }


@router.get("/collections/{role}")
def collections_for_role(role: str, user: Annotated[User, Depends(get_current_user)]) -> dict:
    if role != user.role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="You can only view collections for your own role")
    return {
        "role": role,
        "collections": sorted(c for c, roles in COLLECTION_ROLES.items() if role in roles),
    }
```

### `backend/app/main.py`

```python
from fastapi import FastAPI

from app.routes.auth import router as auth_router
from app.routes.users import router as users_router

app = FastAPI(title="CounselBot")

app.include_router(auth_router)
app.include_router(users_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

### `backend/app/schemas.py`

Holds one model, `TokenResponse`, with `access_token: str` and `token_type: str`. The login route returns it.

### Tests

- `backend/tests/test_access_controls.py`: three named cases (the Falcon document for an assigned corporate counsel, an unassigned one, and a paralegal blocked by the document's access roles), plus eight parameterized document counts, one per seed user.
- `backend/tests/test_auth_routes.py`: login success, wrong password, unknown user, `/me` without a token, `/me` with a token signed with the wrong secret, `/me` with an expired token, `/me` returning the current user, and `/collections/{role}` for two roles, and a 403 when a user asks for another role's collections.

Run from the project root:

```bash
uv run pytest -v
```

## Decisions

**Access rule**
- Three checks, all must pass, default deny: (1) the collection allows the user's role, (2) the document's `access_roles` includes the role, (3) the matter is `NONE`, is assigned to the user, or the user has `*`.
- The collection-to-role table comes from the brief.
- Unknown collections get an empty role set, so they fail closed.

**User model**
- `User` is a frozen dataclass, so a user object can't be changed after creation.
- `matters` is a `frozenset`, and access lists are sets, because order doesn't matter and membership tests are fast.

**Access rule data structures**
- **Sets, not lists, for access lists.** `COLLECTION_ROLES` values and `matters` are sets. The checks ask only "is this in the set?", so a set answers directly and rejects repeats. Order does not matter here. A list would give the same results, but the set states the intent.
- **Frozen user.** `User` is a frozen dataclass and `matters` is a `frozenset`. This stops accidental changes in code. It is not a security boundary: the server takes role and matters from the signed token, never from client input.

**Tokens**
- HS256 with one shared secret, not RS256. There is one server, so public-key signing adds no benefit.
- Claims are `sub`, `role`, `matters`, and `exp`.
- Access tokens last 30 minutes. There are no refresh tokens, since refresh needs server-side storage we are not building yet.
- Every protected request decodes the token. Tokens with missing claims are rejected with 401.

**Passwords**
- Hashed with `pwdlib`'s recommended algorithm (Argon2).
- Unknown usernames still run a password check against a dummy hash, so response time does not reveal which usernames exist.
- The demo hashes are computed from the plain-text seed passwords at startup. A real system would store hashes in a database.

**Routes**
- No `/api/v1` prefix. Routes are `/login`, `/me`, `/collections/{role}`, and `/health`. This keeps `tokenUrl="login"` in `auth.py` correct for Swagger's Authorize button.
- `/login` takes form data (`OAuth2PasswordRequestForm`), which is the format Swagger sends.
- Failed logins return 401 with `WWW-Authenticate: Bearer`.

**Configuration**
- Plain constants in `config.py`, not a `Settings` class. Every file imports the same names.
- Paths are built from the project root, not hard-coded to one computer.
- `JWT_SECRET` comes from `.env`. The app refuses to start without it.

**Deliberately left out of Phase 1**
- Organizations, registration, logout, and refresh tokens (not in the brief).
- Redis rate limiting (Phase 5, if we use it).
- CORS (Phase 6, when the Next.js frontend needs it).
- TrustedHost middleware (only matters once the app is deployed).
- Custom exception classes. The routes use `HTTPException`.

**Type checking**
- Pylance set to basic mode. Strict mode flagged every unannotated parameter without catching real errors.

**Testing**
- Tests use pytest and FastAPI's `TestClient`, so no server needs to run.
- The wrong-secret and expired-token tests build their own tokens, which is how you test failure cases without waiting for real tokens to expire.

## Commands used

Run from `backend/` unless noted. The project's virtual environment is at the root, so `uv run` picks it up from either folder.

### Setup

```bash
# Create the project environment and install dependencies (run from the root folder)
uv venv --clear
uv add fastapi pyjwt "pwdlib[argon2]" python-dotenv python-multipart uvicorn
uv add --dev pytest httpx

# Generate a JWT secret and save it in backend/.env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
# Then add to backend/.env:  JWT_SECRET=<the value printed above>
```

### Run the server

```bash
cd backend
uv run uvicorn app.main:app --reload
```

Swagger UI: `http://localhost:8000/docs`

### Test the routes by hand

```bash
# Login and capture the token
TOKEN=$(curl -s -X POST http://localhost:8000/login \
  -d "username=gc.sharma&password=demo@123" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/me
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/collections/general_counsel
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/collections/paralegal
curl http://localhost:8000/health
```

Expected: `/me` returns `gc.sharma`, `general_counsel`, `["*"]`, and five collections. `/collections/general_counsel` returns the five collections. `/collections/paralegal` returns 403, because `gc.sharma` may only view `general_counsel`. `/health` returns `{"status": "ok"}`.

### Check the registered routes

```bash
uv run python -c "from app.main import app; print(list(app.openapi()['paths']))"
```

Expected: `['/login', '/me', '/collections/{role}', '/health']`

### Run the tests

Run from the root folder:

```bash
uv run pytest -v
```

Expected: 20 passed.

### Search for leftover names from the other repo

```bash
grep -rn "api/v1\|api_prefix\|auth/login\|auth/me\|core.exceptions\|core.logging" app
```

Expected: no output from `.py` files. Ignore matches inside `__pycache__`.

### Remove unused packages

```bash
uv remove passlib pydantic-settings
```

## JWT SEcret to Generate

- `JWT_SECRET` :- Generate a 48-byte value with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
