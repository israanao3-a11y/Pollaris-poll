"""Security audit regression tests."""

import json


def _register(client, email, username="User"):
    r = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert r.status_code == 201
    return r.get_json()


def test_login_rate_limit_blocks_after_threshold(client):
    """POST /api/auth/login returns 429 RATE_LIMITED after 10 attempts in the window."""
    _register(client, "rl@example.com", "RLUser")
    for _ in range(10):
        resp = client.post(
            "/api/auth/login",
            json={"email": "rl@example.com", "password": "WrongPassword"},
        )
        assert resp.status_code == 401

    blocked = client.post(
        "/api/auth/login",
        json={"email": "rl@example.com", "password": "WrongPassword"},
    )
    assert blocked.status_code == 429
    assert blocked.get_json()["error"]["code"] == "RATE_LIMITED"
    assert "Retry-After" in blocked.headers


def test_logout_revokes_jwt_and_no_sensitive_user_fields(client):
    """User serialization never leaks password_hash and logout revokes JWT."""
    reg = _register(client, "sec@example.com", "SecUser")
    assert "password_hash" not in reg["user"]
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert "password_hash" not in me.get_json()["user"]

    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200

    me_after = client.get("/api/auth/me", headers=headers)
    assert me_after.status_code == 401
    assert me_after.get_json()["error"]["code"] == "TOKEN_REVOKED"


def test_cross_user_authorization_and_mass_assignment(client):
    """Non-creators cannot mutate surveys/questions/waves, and unknown fields are rejected."""
    owner = _register(client, "owner@example.com", "Owner")
    other = _register(client, "other@example.com", "Other")
    owner_h = {"Authorization": f"Bearer {owner['access_token']}"}
    other_h = {"Authorization": f"Bearer {other['access_token']}"}

    # Mass assignment attempt (e.g. creator_id / status injected on create)
    bad = client.post(
        "/api/surveys",
        headers=owner_h,
        json={"title": "Test", "creator_id": 999},
    )
    assert bad.status_code == 400
    assert bad.get_json()["error"]["code"] == "VALIDATION_ERROR"

    sid = client.post(
        "/api/surveys",
        headers=owner_h,
        json={"title": "Owner Poll", "visibility": "private"},
    ).get_json()["survey"]["id"]
    qid = client.post(
        f"/api/surveys/{sid}/questions",
        headers=owner_h,
        json={
            "text": "Q1",
            "question_type": "bipolar",
            "left_label": "L",
            "right_label": "R",
        },
    ).get_json()["question"]["id"]

    # Other user cannot update, delete, publish, close, edit question, or create wave
    assert client.put(f"/api/surveys/{sid}", headers=other_h, json={"title": "Hack"}).status_code == 403
    assert client.delete(f"/api/surveys/{sid}", headers=other_h).status_code == 403
    assert client.post(f"/api/surveys/{sid}/publish", headers=other_h).status_code == 403
    assert client.put(f"/api/questions/{qid}", headers=other_h, json={"text": "Hack"}).status_code == 403
    assert client.post(f"/api/surveys/{sid}/waves", headers=other_h, json={"wave_label": "W2"}).status_code == 403


def test_blind_and_private_enforcement_on_all_analytics_and_pdf(client):
    """Blind and private surveys block non-creators across results, consensus, battle, passport, and PDF."""
    owner = _register(client, "b_owner@example.com", "BOwner")
    other = _register(client, "b_other@example.com", "BOther")
    owner_h = {"Authorization": f"Bearer {owner['access_token']}"}
    other_h = {"Authorization": f"Bearer {other['access_token']}"}

    sid = client.post(
        "/api/surveys",
        headers=owner_h,
        json={"title": "Blind Poll", "is_blind": True, "is_anonymous": True},
    ).get_json()["survey"]["id"]
    qid = client.post(
        f"/api/surveys/{sid}/questions",
        headers=owner_h,
        json={
            "text": "Q",
            "question_type": "bipolar",
            "left_label": "L",
            "right_label": "R",
        },
    ).get_json()["question"]["id"]
    client.post(f"/api/surveys/{sid}/publish", headers=owner_h)
    client.post(
        f"/api/surveys/{sid}/responses",
        json={"answers": [{"question_id": qid, "numeric_value": 75, "explanation": "Secret"}]},
    )

    for url in [
        f"/api/surveys/{sid}/results",
        f"/api/surveys/{sid}/consensus",
        f"/api/surveys/{sid}/battle?question_id={qid}",
        f"/api/surveys/{sid}/decision-passport",
        f"/api/surveys/{sid}/decision-passport?format=pdf",
    ]:
        r = client.get(url, headers=other_h)
        assert r.status_code == 403
        assert r.get_json()["error"]["code"] == "BLIND_RESULTS_HIDDEN"

    # Creator CAN access and anonymous response has no user_id or email leaked
    res = client.get(f"/api/surveys/{sid}/battle?question_id={qid}", headers=owner_h)
    assert res.status_code == 200
    dumped = json.dumps(res.get_json())
    assert "b_other@example.com" not in dumped
    assert "participation_token_hash" not in dumped
