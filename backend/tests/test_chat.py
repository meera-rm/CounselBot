"""Phase 5 checks for /chat. The LLM and retrieval calls are mocked, so these cost nothing."""

import pytest
from fastapi.testclient import TestClient

from app.access_control import User
from app.auth import create_access_token
from app.main import app
from app.sql_rag import ROLE_RESTRICTED

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_redis(monkeypatch):
    # Chat tests check routing and validation, not logout. Skip the Redis revocation lookup.
    import app.auth as auth_module
    monkeypatch.setattr(auth_module, "is_revoked", lambda jti: False)


def auth(role: str, matters: set[str]) -> dict:
    user = User(f"test_{role}", role, frozenset(matters))
    return {"Authorization": f"Bearer {create_access_token(user)}"}


def test_role_and_matters_in_body_are_rejected():
    r = client.post("/chat", json={"question": "hi", "role": "general_counsel"},
                    headers=auth("paralegal", {"MTR-017"}))
    assert r.status_code == 422


def test_paralegal_asking_about_litigation_is_role_restricted():
    r = client.post("/chat", json={"question": "What litigation is open?"},
                    headers=auth("paralegal", {"MTR-017"}))
    body = r.json()
    assert body["access_status"] == "role_restricted"
    assert body["sources"] == []
    assert body["retrieval_type"] == "hybrid_rag"
    assert body["answer"] == ("As a paralegal, you don't have access to litigation documents. "
                              "I can only answer questions from the contracts and general collections.")


def test_paralegal_numeric_question_is_role_restricted():
    r = client.post("/chat", json={"question": "How many contracts are there?"},
                    headers=auth("paralegal", {"MTR-017"}))
    assert r.json()["access_status"] == "role_restricted"
    assert r.json()["retrieval_type"] == "sql_rag"
    assert r.json()["answer"] == ("As a paralegal, you don't have access to database figures. "
                                  "I can only answer questions from the contracts and general collections.")


def test_corporate_litigation_sql_is_role_restricted(monkeypatch):
    import app.routes.chat as chat
    monkeypatch.setattr(chat, "sql_rag_chain", lambda q, m: ROLE_RESTRICTED)
    r = client.post("/chat", json={"question": "What is the total claim amount in litigation cases?"},
                    headers=auth("corporate_counsel", {"MTR-031"}))
    assert r.json()["access_status"] == "role_restricted"


def test_numeric_question_uses_sql_path(monkeypatch):
    import app.routes.chat as chat
    monkeypatch.setattr(chat, "sql_rag_chain", lambda q, m: "₹ 3,930 lakh")
    r = client.post("/chat", json={"question": "What is the total contract value for MTR-017?"},
                    headers=auth("corporate_counsel", {"MTR-017"}))
    body = r.json()
    assert body == {"answer": "₹ 3,930 lakh", "sources": [], "retrieval_type": "sql_rag",
                    "role": "corporate_counsel", "access_status": "ok"}


def test_no_accessible_results_is_neutral(monkeypatch):
    import app.routes.chat as chat
    monkeypatch.setattr(chat, "search", lambda user, q: {"status": "no_accessible_results", "results": []})
    r = client.post("/chat", json={"question": "What is the notice period?"},
                    headers=auth("paralegal", {"MTR-017"}))
    body = r.json()
    assert body["access_status"] == "no_accessible_results"
    assert body["sources"] == []
    assert body["answer"] == ("I couldn't find anything relevant in the documents you are "
                              "authorised to access.")


def test_model_neutral_reply_is_no_accessible_results(monkeypatch):
    import app.routes.chat as chat
    hit = {"status": "answered", "results": [{
        "text": "unrelated", "source_document": "Handbook.pdf", "section_title": "1.1",
        "collection": "general", "score": -4.0, "doc_id": "X", "access_roles": [],
        "matter_id": "NONE", "chunk_index": 0}]}
    monkeypatch.setattr(chat, "search", lambda user, q: hit)
    monkeypatch.setattr(chat, "ask", lambda instructions, text: chat.NO_RESULTS)
    r = client.post("/chat", json={"question": "What are the Project Falcon transaction terms?"},
                    headers=auth("paralegal", {"MTR-017"}))
    body = r.json()
    assert body["access_status"] == "no_accessible_results"
    assert body["sources"] == []
    assert body["answer"] == chat.NO_RESULTS


def _two_chunk_hit():
    return {"status": "answered", "results": [
        {"text": "a", "source_document": "A.pdf", "section_title": "1. Used", "collection": "general",
         "score": 2.0, "doc_id": "A", "access_roles": [], "matter_id": "NONE", "chunk_index": 0},
        {"text": "b", "source_document": "B.pdf", "section_title": "2. Unused", "collection": "general",
         "score": 1.0, "doc_id": "B", "access_roles": [], "matter_id": "NONE", "chunk_index": 1}]}


def _termination_hit():
    return {"status": "answered", "results": [
        {"text": "Notice period termination requires thirty days written notice.", "source_document": "A.pdf",
         "section_title": "1. Termination", "collection": "general", "score": 2.0, "doc_id": "A",
         "access_roles": [], "matter_id": "NONE", "chunk_index": 0},
        {"text": "Parking permits are issued by the facilities team.", "source_document": "B.pdf",
         "section_title": "2. Parking", "collection": "general", "score": 1.0, "doc_id": "B",
         "access_roles": [], "matter_id": "NONE", "chunk_index": 1}]}


def test_only_sections_sharing_words_with_answer_are_sources(monkeypatch):
    import app.routes.chat as chat
    monkeypatch.setattr(chat, "search", lambda user, q: _termination_hit())
    monkeypatch.setattr(chat, "ask", lambda i, t: "Notice period is thirty days for termination.\nSections used: 1. Termination")
    r = client.post("/chat", json={"question": "anything"}, headers=auth("paralegal", {"MTR-017"}))
    body = r.json()
    assert body["answer"] == "Notice period is thirty days for termination."
    assert [s["section_title"] for s in body["sources"]] == ["1. Termination"]


def test_missing_sections_line_still_filters_by_words(monkeypatch):
    import app.routes.chat as chat
    monkeypatch.setattr(chat, "search", lambda user, q: _termination_hit())
    monkeypatch.setattr(chat, "ask", lambda i, t: "Notice period is thirty days for termination.\nSections used: none")
    r = client.post("/chat", json={"question": "anything"}, headers=auth("paralegal", {"MTR-017"}))
    assert r.json()["access_status"] == "ok"
    assert [s["section_title"] for s in r.json()["sources"]] == ["1. Termination"]


def test_document_answer_returns_sources(monkeypatch):
    import app.routes.chat as chat
    hit = {"status": "answered", "results": [{
        "text": "Notice period for termination is 30 days in writing.", "source_document": "Contract_Terms.pdf",
        "section_title": "6. Termination", "collection": "contracts", "score": 3.6,
        "doc_id": "VLH-CON-002", "access_roles": [], "matter_id": "NONE", "chunk_index": 1}]}
    monkeypatch.setattr(chat, "search", lambda user, q: hit)
    monkeypatch.setattr(chat, "ask", lambda instructions, text: "Notice period for termination is 30 days.\nSections used: 6. Termination")
    r = client.post("/chat", json={"question": "What is the notice period for termination?"},
                    headers=auth("paralegal", {"MTR-017"}))
    body = r.json()
    assert body["access_status"] == "ok"
    assert body["retrieval_type"] == "hybrid_rag"
    assert body["sources"] == [{"source_document": "Contract_Terms.pdf",
                                "section_title": "6. Termination", "collection": "contracts"}]
