
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from app.auth import redis_client
from app.retrieval import COLLECTION
from app.retrieval import _client as qdrant_client
from app.routes.auth import router as auth_router
from app.routes.chat import router as chat_router
from app.routes.users import router as users_router

app = FastAPI(title="CounselBot")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(chat_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness: the API process is running."""
    return {"status": "ok"}


@app.get("/ready")
def ready(response: Response) -> dict[str, str]:
    """Readiness: Redis answers and the Qdrant collection exists. Returns 503 otherwise."""
    checks = {}
    try:
        redis_client.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "down"
    try:
        checks["qdrant"] = "ok" if qdrant_client().collection_exists(COLLECTION) else "missing collection"
    except Exception:
        checks["qdrant"] = "down"

    all_ok = all(v == "ok" for v in checks.values())
    if not all_ok:
        response.status_code = 503
    return {"status": "ok" if all_ok else "unavailable", **checks}
