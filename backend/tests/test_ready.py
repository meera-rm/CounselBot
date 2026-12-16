"""Readiness checks, with Redis and Qdrant stubbed so these run without either service."""

import pytest
from fastapi.testclient import TestClient

import app.main as main


class FakeRedis:
    def __init__(self, ok=True):
        self.ok = ok

    def ping(self):
        if not self.ok:
            raise ConnectionError("redis down")
        return True


class FakeQdrant:
    def __init__(self, exists=True, ok=True):
        self.exists, self.ok = exists, ok

    def collection_exists(self, name):
        if not self.ok:
            raise ConnectionError("qdrant down")
        return self.exists


client = TestClient(main.app)


def test_ready_ok_when_both_services_up(monkeypatch):
    monkeypatch.setattr(main, "redis_client", FakeRedis())
    monkeypatch.setattr(main, "qdrant_client", lambda: FakeQdrant())
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "redis": "ok", "qdrant": "ok"}


def test_ready_503_when_redis_down(monkeypatch):
    monkeypatch.setattr(main, "redis_client", FakeRedis(ok=False))
    monkeypatch.setattr(main, "qdrant_client", lambda: FakeQdrant())
    r = client.get("/ready")
    assert r.status_code == 503
    assert r.json() == {"status": "unavailable", "redis": "down", "qdrant": "ok"}


def test_ready_503_when_qdrant_collection_missing(monkeypatch):
    monkeypatch.setattr(main, "redis_client", FakeRedis())
    monkeypatch.setattr(main, "qdrant_client", lambda: FakeQdrant(exists=False))
    r = client.get("/ready")
    assert r.status_code == 503
    assert r.json()["qdrant"] == "missing collection"


def test_ready_503_when_qdrant_down(monkeypatch):
    monkeypatch.setattr(main, "redis_client", FakeRedis())
    monkeypatch.setattr(main, "qdrant_client", lambda: FakeQdrant(ok=False))
    r = client.get("/ready")
    assert r.status_code == 503
    assert r.json()["qdrant"] == "down"


def test_health_still_ok_without_services(monkeypatch):
    assert client.get("/health").json() == {"status": "ok"}
