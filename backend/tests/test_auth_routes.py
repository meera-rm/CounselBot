
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import ALGORITHM, JWT_SECRET
from app.main import app


client = TestClient(app)



def login(username: str, password: str):
    return client.post("/login", data={"username": username, "password": password})


def token_for(username: str = "gc.sharma", password: str = "demo@123") -> str:
    return login(username, password).json()["access_token"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_success_returns_token():
    response = login("gc.sharma", "demo@123")
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_login_wrong_password_returns_401():
    response = login("gc.sharma", "wrong-password")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_unknown_user_returns_401():
    response = login("nobody", "demo@123")
    assert response.status_code == 401


def test_me_without_token_returns_401():
    assert client.get("/me").status_code == 401


def test_me_with_wrong_secret_returns_401():
    payload = {
        "sub": "gc.sharma",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
        "jti": "forged-test-id",
    }
    bad_token = jwt.encode(payload, "x" * 48, algorithm=ALGORITHM)
    response = client.get("/me", headers={"Authorization": f"Bearer {bad_token}"})
    assert response.status_code == 401


def test_me_with_expired_token_returns_401():
    expired = jwt.encode(
        {
            "sub": "gc.sharma",
            "role": "general_counsel",
            "matters": ["*"],
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        JWT_SECRET,
        algorithm=ALGORITHM,
    )
    response = client.get("/me", headers=auth_header(expired))
    assert response.status_code == 401


def test_me_returns_current_user():
    response = client.get("/me", headers=auth_header(token_for()))
    body = response.json()
    assert body["username"] == "gc.sharma"
    assert body["role"] == "general_counsel"
    assert body["matters"] == ["*"]


@pytest.mark.parametrize(
    "username, password, role, expected",
    [
        ("para.sneha", "demo@123", "paralegal", ["contracts", "general"]),
        ("gc.sharma", "demo@123", "general_counsel", ["compliance", "contracts", "general", "ip", "litigation"]),
    ],
)
def test_collections_for_role(username, password, role, expected):
    headers = auth_header(token_for(username, password))
    response = client.get(f"/collections/{role}", headers=headers)
    assert response.json()["collections"] == expected


def test_collections_for_other_role_returns_403():
    response = client.get("/collections/general_counsel", headers=auth_header(token_for("para.sneha")))
    assert response.status_code == 403


def test_logout_revokes_token():

    token = client.post("/login", data={"username": "gc.sharma", "password": "demo@123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/me", headers=headers).status_code == 200

    assert client.post("/logout", headers=headers).status_code == 200

    assert client.get("/me", headers=headers).status_code == 401