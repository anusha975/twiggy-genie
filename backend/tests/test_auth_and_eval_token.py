from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(db_session):
    app = create_app()
    with TestClient(app) as c:
        yield c


def test_register_login_and_me(client: TestClient) -> None:
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "alice@example.com",
            "password": "StrongPassword123!",
            "full_name": "Alice",
            "diet": "eggetarian",
            "allergens": ["Peanut"],
            "default_city": "Bengaluru",
            "budget_inr": 600,
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert "token" in data
    assert data["user"]["diet"] == "eggetarian"
    assert data["user"]["allergens"] == ["peanut"]
    assert data["user"]["budget_inr"] == 600
    assert len(data["user"]["addresses"]) == 1

    # Duplicate email blocked
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Wrong password blocked
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login works
    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    token = login.json()["token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Reject missing token
    assert client.get("/api/auth/me").status_code == 401


def test_eval_token_contract_exact(client: TestClient) -> None:
    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body.keys()) == {"token"}
    token = body["token"]
    assert isinstance(token, str) and len(token) > 20

    # Token resolves to fresh isolated user with exact constraints
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    user = me.json()
    assert user["diet"] == "veg"
    assert user["allergens"] == ["peanut"]
    assert user["default_city"] == "Bengaluru"
    assert user["budget_inr"] == 500
    assert user["is_eval_user"] is True
    assert len(user["addresses"]) == 1

    # Second eval token creates a completely distinct user
    resp2 = client.post(
        "/api/eval/token",
        json={"diet": "eggetarian", "allergens": ["shellfish"], "city": "Mumbai"},
    )
    assert resp2.status_code == 200
    me2 = client.get("/api/auth/me", headers={"Authorization": f"Bearer {resp2.json()['token']}"})
    assert me2.json()["id"] != user["id"]
    assert me2.json()["diet"] == "eggetarian"
    assert me2.json()["budget_inr"] is None


def test_invalid_diet_rejected(client: TestClient) -> None:
    resp = client.post(
        "/api/eval/token",
        json={"diet": "egg", "allergens": [], "city": "Bengaluru"},
    )
    # Canonical value must be 'eggetarian'
    assert resp.status_code == 422
