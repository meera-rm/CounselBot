"""Phase 3 checks. These need Qdrant running with the ingested collection."""

import json

import pytest

from app.access_control import User, is_visible
from app.core.config import USERS_PATH
from app.retrieval import search

QUESTIONS = [
    "What are the Project Falcon transaction terms?",
    "What is the notice period for termination?",
    "What is the anti-bribery policy?",
    "How are settlement payments structured?",
]


def load(username: str) -> User:
    with open(USERS_PATH) as f:
        for u in json.load(f):
            if u["username"] == username:
                return User(u["username"], u["role"], frozenset(u["matters"]))
    raise KeyError(username)


@pytest.mark.parametrize("username", ["gc.sharma", "adv.rao", "adv.nair", "adv.khan",
                                      "comp.deshpande", "comp.bose", "para.sneha"])
@pytest.mark.parametrize("question", QUESTIONS)
def test_every_returned_chunk_is_visible_to_the_user(username, question):
    user = load(username)
    result = search(user, question)
    for r in result["results"]:
        assert is_visible(user, r["collection"], r["access_roles"], r["matter_id"]), (
            f"{username} received {r['doc_id']} which the access rule forbids"
        )


def test_paralegal_never_receives_falcon_chunks():
    sneha = load("para.sneha")
    for question in QUESTIONS:
        for r in search(sneha, question)["results"]:
            assert r["matter_id"] != "MTR-017"


def test_corporate_counsel_assigned_to_falcon_can_receive_falcon_chunks():
    rao = load("adv.rao")
    matters = {r["matter_id"] for r in search(rao, "Project Falcon transaction terms")["results"]}
    assert "MTR-017" in matters


def test_unassigned_counsel_gets_no_falcon_chunks():
    nair = load("adv.nair")
    for question in QUESTIONS:
        for r in search(nair, question)["results"]:
            assert r["matter_id"] != "MTR-017"


def test_chunks_below_relevance_cut_off_are_dropped(monkeypatch):
    # Two chunks above the cut-off, one below: the weak one must not reach the app.
    import app.retrieval as retrieval
    from types import SimpleNamespace

    def payload(doc):
        return {"doc_id": doc, "collection": "general", "access_roles": ["general_counsel"],
                "matter_id": "NONE", "source_document": f"{doc}.pdf", "section_title": "s",
                "chunk_index": 0, "text": "t"}

    fake = [(2.0, SimpleNamespace(payload=payload("A"))),
            (0.5, SimpleNamespace(payload=payload("B"))),
            (-11.0, SimpleNamespace(payload=payload("C")))]
    monkeypatch.setattr(retrieval, "hybrid_candidates", lambda user, question: [object()])
    monkeypatch.setattr(retrieval, "rerank", lambda question, points: fake)
    result = search(load("gc.sharma"), "anything")
    assert result["status"] == "answered"
    assert [r["doc_id"] for r in result["results"]] == ["A", "B"]


def test_all_chunks_below_cut_off_return_neutral_status(monkeypatch):
    import app.retrieval as retrieval
    from types import SimpleNamespace

    low = {"doc_id": "X", "collection": "general", "access_roles": ["general_counsel"],
           "matter_id": "NONE", "source_document": "X.pdf", "section_title": "s",
           "chunk_index": 0, "text": "t"}
    monkeypatch.setattr(retrieval, "hybrid_candidates", lambda user, question: [object()])
    monkeypatch.setattr(retrieval, "rerank",
                        lambda question, points: [(-11.0, SimpleNamespace(payload=low))])
    result = search(load("gc.sharma"), "anything")
    assert result == {"status": "no_accessible_results", "results": []}


def test_no_results_returns_neutral_status(monkeypatch):
    # Force an empty candidate list so the no-results branch runs deterministically.
    import app.retrieval as retrieval

    monkeypatch.setattr(retrieval, "hybrid_candidates", lambda user, question: [])
    result = search(load("comp.bose"), "Project Falcon transaction terms")
    assert result == {"status": "no_accessible_results", "results": []}
