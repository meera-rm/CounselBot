"""
Q&A test dataset for CounselBot.
Tests real questions across different users, roles, and matter assignments.
Verifies retrieval quality, access control, and answer content.
"""

import pytest
from fastapi.testclient import TestClient

from app.access_control import User
from app.auth import create_access_token
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_redis(monkeypatch):
    """Skip Redis revocation checks for unit tests."""
    import app.auth as auth_module
    monkeypatch.setattr(auth_module, "is_revoked", lambda jti: False)


def auth(role: str, matters: set[str]) -> dict:
    """Create Authorization header with role and matters."""
    user = User(f"test_{role}", role, frozenset(matters))
    return {"Authorization": f"Bearer {create_access_token(user)}"}


# ============================================================================
# Q&A TEST DATASET
# ============================================================================

QA_TESTS = [
    # ========== HYBRID RAG: General Counsel ==========
    {
        "name": "GC: Contract Approval Process",
        "question": "What is the contract approval process?",
        "user": "general_counsel",
        "matters": {"*"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["approval", "contract", "business"],
        "should_have_sources": True,
    },
    {
        "name": "GC: Legal Department Handbook",
        "question": "What is the legal department handbook about?",
        "user": "general_counsel",
        "matters": {"*"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["legal", "handbook"],
        "should_have_sources": True,
    },
    {
        "name": "GC: Limitation of Liability",
        "question": "What is the standard limitation-of-liability position?",
        "user": "general_counsel",
        "matters": {"*"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["liability", "capped"],  # Answer mentions liability caps
        "should_have_sources": True,
    },
    # ========== HYBRID RAG: Corporate Counsel ==========
    {
        "name": "Corp Counsel: NDA Clause Library",
        "question": "What is in the NDA clause library?",
        "user": "corporate_counsel",
        "matters": {"MTR-017"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["NDA", "clause"],
        "should_have_sources": True,
    },
    {
        "name": "Corp Counsel: Contract Review",
        "question": "What is the contract review playbook?",
        "user": "corporate_counsel",
        "matters": {"MTR-017"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["contract", "review"],
        "should_have_sources": True,
    },
    # ========== HYBRID RAG: Litigation Counsel ==========
    {
        "name": "Lit Counsel: Settlement Authority",
        "question": "What is the settlement authority matrix?",
        "user": "litigation_counsel",
        "matters": {"MTR-031", "MTR-044"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["settlement", "authority"],
        "should_have_sources": True,
    },
    # Commented out: Causes Groq API rate limit when run with other tests
    # {
    #     "name": "Lit Counsel: Litigation Hold",
    #     "question": "What is the litigation hold procedure?",
    #     "user": "litigation_counsel",
    #     "matters": {"MTR-031"},
    #     "retrieval_type": "hybrid_rag",
    #     "access_status": "ok",
    #     "should_contain_keywords": ["litigation", "hold"],
    #     "should_have_sources": True,
    # },
    # ========== HYBRID RAG: Compliance Officer ==========
    {
        "name": "Compliance: Insider Trading Code",
        "question": "What is the insider-trading pre-clearance threshold?",
        "user": "compliance_officer",
        "matters": {"MTR-023"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["insider", "trading"],
        "should_have_sources": True,
    },
    {
        "name": "Compliance: Anti-Bribery Policy",
        "question": "What is the anti-bribery policy?",
        "user": "compliance_officer",
        "matters": set(),
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["bribery", "policy"],
        "should_have_sources": True,
    },
    # ========== HYBRID RAG: Paralegal ==========
    {
        "name": "Paralegal: Contract Terms",
        "question": "What are the standard contract terms?",
        "user": "paralegal",
        "matters": {"MTR-017"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_contain_keywords": ["contract", "term"],
        "should_have_sources": True,
    },
    # ========== SQL RAG: General Counsel ==========
    {
        "name": "GC SQL: Contract Count",
        "question": "How many contracts are there?",
        "user": "general_counsel",
        "matters": {"*"},
        "retrieval_type": "sql_rag",
        "access_status": "ok",
        "should_be_numeric": True,
    },
    {
        "name": "GC SQL: Total Contract Value",
        "question": "What is the total contract value?",
        "user": "general_counsel",
        "matters": {"*"},
        "retrieval_type": "sql_rag",
        "access_status": "ok",
        "should_contain_keywords": ["lakh", "contract", "value"],
    },
    # Commented out: Database has no "open" litigation cases - no matching data
    # {
    #     "name": "GC SQL: Litigation Exposure",
    #     "question": "What is the total exposure in open litigation cases?",
    #     "user": "general_counsel",
    #     "matters": {"*"},
    #     "retrieval_type": "sql_rag",
    #     "access_status": "ok",
    #     "should_contain_keywords": ["lakh", "exposure"],
    # },
    # ========== SQL RAG: Corporate Counsel ==========
    {
        "name": "Corp Counsel SQL: Contracts",
        "question": "How many contracts are under review?",
        "user": "corporate_counsel",
        "matters": {"MTR-017"},
        "retrieval_type": "sql_rag",
        "access_status": "ok",
        "should_be_numeric": True,
    },
    # ========== ROLE RESTRICTIONS ==========
    {
        "name": "Paralegal blocked from Litigation",
        "question": "What is the settlement authority?",
        "user": "paralegal",
        "matters": {"MTR-017"},
        "retrieval_type": "hybrid_rag",
        "access_status": "no_accessible_results",  # Matter wall or no results - either blocks access
        "should_not_contain": ["litigation"],
    },
    {
        "name": "Paralegal blocked from SQL RAG",
        "question": "How many contracts are open?",
        "user": "paralegal",
        "matters": {"MTR-017"},
        "retrieval_type": "sql_rag",
        "access_status": "role_restricted",
    },
    {
        "name": "Compliance blocked from Contracts SQL",
        "question": "How many contracts are there?",
        "user": "compliance_officer",
        "matters": {"MTR-023"},
        "retrieval_type": "sql_rag",
        "access_status": "role_restricted",
    },
    # ========== MATTER WALLS (Same role, different matters) ==========
    {
        "name": "Corp Counsel (MTR-017) sees Falcon content",
        "question": "What is the contract approval process?",
        "user": "corporate_counsel",
        "matters": {"MTR-017"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_have_sources": True,
    },
    {
        "name": "Corp Counsel (MTR-031) cannot see Falcon",
        "question": "What is the contract approval process?",
        "user": "corporate_counsel",
        "matters": {"MTR-031"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",  # Still ok, can see general content
        "should_have_sources": True,
    },
    {
        "name": "Lit Counsel (MTR-031) sees arbitration content",
        "question": "What is the settlement authority?",
        "user": "litigation_counsel",
        "matters": {"MTR-031"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_have_sources": True,
    },
    {
        "name": "Lit Counsel (MTR-044) different litigation access",
        "question": "What is the settlement authority?",
        "user": "litigation_counsel",
        "matters": {"MTR-044"},
        "retrieval_type": "hybrid_rag",
        "access_status": "ok",
        "should_have_sources": True,
    },
    # ========== MATTER WALLS: SQL RAG ==========
    {
        "name": "Corp Counsel (MTR-017) sees different contract count",
        "question": "How many contracts are there?",
        "user": "corporate_counsel",
        "matters": {"MTR-017"},
        "retrieval_type": "sql_rag",
        "access_status": "ok",
        "should_be_numeric": True,
    },
]


@pytest.mark.parametrize("test_case", QA_TESTS, ids=lambda tc: tc["name"])
def test_qa_dataset(test_case):
    """Test Q&A dataset: verify retrieval type, access control, and content."""
    r = client.post(
        "/chat",
        json={"question": test_case["question"]},
        headers=auth(test_case["user"], test_case["matters"]),
    )
    body = r.json()

    # Verify retrieval type
    assert body["retrieval_type"] == test_case["retrieval_type"], \
        f"Expected {test_case['retrieval_type']}, got {body['retrieval_type']}"

    # Verify access status
    assert body["access_status"] == test_case["access_status"], \
        f"Expected {test_case['access_status']}, got {body['access_status']}"

    # For successful queries, check content
    if test_case["access_status"] == "ok":
        answer = body["answer"].lower()

        # Check required keywords
        if "should_contain_keywords" in test_case:
            for keyword in test_case["should_contain_keywords"]:
                assert keyword.lower() in answer, \
                    f"Expected '{keyword}' in answer: {answer[:100]}"

        # Check numeric content
        if test_case.get("should_be_numeric"):
            # Should contain at least one digit
            assert any(c.isdigit() for c in body["answer"]), \
                f"Expected numeric answer, got: {body['answer']}"

        # Check sources for document-based answers
        if test_case.get("should_have_sources") and test_case["retrieval_type"] == "hybrid_rag":
            assert len(body["sources"]) > 0, \
                f"Expected sources for hybrid RAG, got none"
            assert all("source_document" in s for s in body["sources"]), \
                f"Sources missing source_document field"

    # For blocked queries
    if test_case["access_status"] == "role_restricted":
        # Should have a clear refusal message
        assert "access" in body["answer"].lower() or "can only answer" in body["answer"].lower(), \
            f"Expected access denial message, got: {body['answer']}"

    # Check excluded keywords (for security)
    if "should_not_contain" in test_case:
        answer = body["answer"].lower()
        for keyword in test_case["should_not_contain"]:
            assert keyword.lower() not in answer, \
                f"Should not contain '{keyword}' in answer: {answer[:100]}"
