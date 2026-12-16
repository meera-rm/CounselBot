"""Phase 3: hybrid retrieval with access filter, RRF fusion, and reranking.

Flow: access filter (in every branch) -> dense + sparse prefetch -> RRF fusion
-> top 10 -> cross-encoder rerank -> top 3.
"""

import logging
import os
from functools import lru_cache

from fastembed import SparseTextEmbedding, TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder
from qdrant_client import QdrantClient
from qdrant_client.models import (
    FieldCondition,
    Filter,
    Fusion,
    FusionQuery,
    MatchAny,
    MatchValue,
    Prefetch,
    SparseVector,
)

from app.access_control import COLLECTION_ROLES, User, is_visible

logger = logging.getLogger(__name__)

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION = "counselbot_documents"
DENSE_MODEL = "BAAI/bge-small-en-v1.5"
SPARSE_MODEL = "Qdrant/bm25"
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
PREFETCH_LIMIT = 10
FUSED_LIMIT = 10
FINAL_K = 5
# Reranker score below which a chunk is dropped as clearly unrelated. The score depends only on
# the question and chunk text, and relevant chunks have scored as low as -10.4 (the Harbor findings
# section), so this is a loose floor. The LLM makes the final relevance call and replies with the
# neutral sentence when needed.
RELEVANCE_MIN_SCORE = -10.5


@lru_cache(maxsize=1)
def _client() -> QdrantClient:
    return QdrantClient(QDRANT_URL)


@lru_cache(maxsize=1)
def _dense() -> TextEmbedding:
    return TextEmbedding(model_name=DENSE_MODEL)


@lru_cache(maxsize=1)
def _sparse() -> SparseTextEmbedding:
    return SparseTextEmbedding(model_name=SPARSE_MODEL)


@lru_cache(maxsize=1)
def _reranker() -> TextCrossEncoder:
    return TextCrossEncoder(model_name=RERANK_MODEL)


def access_filter(user: User) -> Filter:
    """Broad Qdrant filter: get candidates that have user.role in access_roles.
    Python-side filtering in hybrid_candidates() uses is_visible() for the final check.
    """
    return Filter(must=[
        FieldCondition(key="access_roles", match=MatchValue(value=user.role)),
    ])


def hybrid_candidates(user: User, question: str):
    """One Qdrant query: dense and sparse prefetch, both filtered, fused with RRF.
    Then apply is_visible() to enforce the full access control rule.
    """
    flt = access_filter(user)
    dense_vec = next(iter(_dense().embed([question]))).tolist()
    sp = next(iter(_sparse().embed([question])))
    sparse_vec = SparseVector(indices=sp.indices.tolist(), values=sp.values.tolist())

    response = _client().query_points(
        collection_name=COLLECTION,
        prefetch=[
            Prefetch(query=dense_vec, using="dense", filter=flt, limit=PREFETCH_LIMIT),
            Prefetch(query=sparse_vec, using="sparse", filter=flt, limit=PREFETCH_LIMIT),
        ],
        query=FusionQuery(fusion=Fusion.RRF),
        query_filter=flt,
        limit=FUSED_LIMIT,
        with_payload=True,
    )
    # Apply is_visible() to enforce matter + collection + role logic
    visible_points = []
    for p in response.points:
        if is_visible(user, p.payload["collection"], p.payload["access_roles"], p.payload["matter_id"]):
            visible_points.append(p)

    for rank, p in enumerate(visible_points, 1):
        logger.info("RRF rank=%d doc=%s chunk=%s rrf=%.4f",
                    rank, p.payload["doc_id"], p.payload["chunk_index"], p.score)
    return visible_points


def rerank(question: str, points) -> list[tuple[float, object]]:
    """Score each (question, chunk) pair with the cross-encoder; keep the top FINAL_K."""
    texts = [p.payload["text"] for p in points]
    scores = list(_reranker().rerank(question, texts))
    ranked = sorted(zip(scores, points), key=lambda pair: pair[0], reverse=True)
    for rank, (score, p) in enumerate(ranked, 1):
        logger.info("rerank rank=%d score=%.4f doc=%s chunk=%s",
                    rank, score, p.payload["doc_id"], p.payload["chunk_index"])
    return ranked[:FINAL_K]


def search(user: User, question: str) -> dict:
    """Return the top chunks this user may see, or the neutral no-results status."""
    points = hybrid_candidates(user, question)
    if not points:
        return {"status": "no_accessible_results", "results": []}

    top = [(score, p) for score, p in rerank(question, points) if score >= RELEVANCE_MIN_SCORE]
    if not top:
        return {"status": "no_accessible_results", "results": []}

    results = []
    for score, p in top:
        results.append({
            "score": float(score),
            "doc_id": p.payload["doc_id"],
            "collection": p.payload["collection"],
            "access_roles": p.payload["access_roles"],
            "matter_id": p.payload["matter_id"],
            "section_title": p.payload.get("section_title", ""),
            "source_document": p.payload["source_document"],
            "chunk_index": p.payload["chunk_index"],
            "text": p.payload["text"],
        })
    return {"status": "answered", "results": results}
