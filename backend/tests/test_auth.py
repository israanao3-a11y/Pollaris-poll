"""Tests for Phase 3 authentication, validation, and JWT blocklist revocation."""


def test_register_success_and_password_never_returned(client):
    """POST /api/auth/register creates a user, hashes password, and returns token."""
    resp = client.post(
        "/api/auth/register",
        json={
            "username": "Alice",
            "email": "Alice@Example.com",
            "password": "Password123",
        },
    )
    assert resp.status_code == 201
    data = resp.get_json()
    assert "access_token" in data
    assert data["user"]["username"] == "Alice"
    assert data["user"]["email"] == "alice@example.com"
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]


def test_register_invalid_email_and_duplicate_email(client):
    """Invalid emails return 400 and duplicate emails return 409."""
    bad = client.post(
        "/api/auth/register",
        json={"username": "Bob", "email": "not-an-email", "password": "Password123"},
    )
    assert bad.status_code == 400
    assert bad.get_json()["error"]["code"] == "VALIDATION_ERROR"

    first = client.post(
        "/api/auth/register",
        json={"username": "Bob", "email": "bob@example.com", "password": "Password123"},
    )
    assert first.status_code == 201

    dup = client.post(
        "/api/auth/register",
        json={"username": "Bobby", "email": "BOB@example.com", "password": "Password123"},
    )
    assert dup.status_code == 409
    assert dup.get_json()["error"]["code"] == "CONFLICT"


def test_login_no_user_enumeration(client):
    """Wrong password and unknown email produce the exact same 401 error."""
    client.post(
        "/api/auth/register",
        json={"username": "Carol", "email": "carol@example.com", "password": "Password123"},
    )

    wrong_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "carol@example.com", "password": "WrongPassword"},
    )

    assert wrong_email.status_code == 401
    assert wrong_pw.status_code == 401
    assert wrong_email.get_json() == wrong_pw.get_json()


def test_me_and_logout_blocklist(client):
    """GET /api/auth/me works with valid token and is rejected after POST /logout."""
    reg = client.post(
        "/api/auth/register",
        json={"username": "Dave", "email": "dave@example.com", "password": "Password123"},
    )
    token = reg.get_json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me_ok = client.get("/api/auth/me", headers=headers)
    assert me_ok.status_code == 200
    assert me_ok.get_json()["user"]["email"] == "dave@example.com"
    assert "password_hash" not in me_ok.get_json()["user"]

    logout_resp = client.post("/api/auth/logout", headers=headers)
    assert logout_resp.status_code == 200

    me_revoked = client.get("/api/auth/me", headers=headers)
    assert me_revoked.status_code == 401
    assert me_revoked.get_json()["error"]["code"] == "TOKEN_REVOKED"


def test_me_requires_authentication(client):
    """GET /api/auth/me without a token returns standardized 401 JSON."""
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
    assert resp.get_json()["error"]["code"] == "UNAUTHORIZED"
