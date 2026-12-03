"""Tests for Phase 6 platform overview and public stats endpoints."""


def _register(client, email, username="user"):
    r = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.get_json()['access_token']}"}


def test_overview_stats_auth_and_aggregation(client):
    """GET /api/stats/overview requires auth and aggregates creator's real metrics."""
    assert client.get("/api/stats/overview").status_code == 401

    alice = _register(client, "ov_a@example.com", "Alice")
    bob = _register(client, "ov_b@example.com", "Bob")

    # Empty state for Alice
    empty = client.get("/api/stats/overview", headers=alice).get_json()
    assert empty["total_surveys"] == 0
    assert empty["total_participants"] == 0
    assert empty["total_votes"] == 0

    # Alice creates a published survey with 2 questions
    sid = client.post(
        "/api/surveys",
        headers=alice,
        json={"title": "Alice Poll", "is_anonymous": True},
    ).get_json()["survey"]["id"]
    q1 = client.post(
        f"/api/surveys/{sid}/questions",
        headers=alice,
        json={
            "text": "Q1",
            "question_type": "bipolar",
            "left_label": "L",
            "right_label": "R",
        },
    ).get_json()["question"]["id"]
    q2 = client.post(
        f"/api/surveys/{sid}/questions",
        headers=alice,
        json={"text": "Q2", "question_type": "yes_no"},
    ).get_json()["question"]
    assert client.post(f"/api/surveys/{sid}/publish", headers=alice).status_code == 200

    # Bob creates his own survey (must NOT appear in Alice's overview)
    bob_sid = client.post(
        "/api/surveys",
        headers=bob,
        json={"title": "Bob Poll", "is_anonymous": True},
    ).get_json()["survey"]["id"]
    bob_q = client.post(
        f"/api/surveys/{bob_sid}/questions",
        headers=bob,
        json={"text": "Bob Q", "question_type": "open_ended"},
    ).get_json()["question"]["id"]
    assert client.post(f"/api/surveys/{bob_sid}/publish", headers=bob).status_code == 200
    client.post(
        f"/api/surveys/{bob_sid}/responses",
        json={"answers": [{"question_id": bob_q, "text_value": "Bob vote"}]},
    )

    # 2 responses on Alice's survey (2 votes each = 4 votes)
    for val in [30, 70]:
        assert (
            client.post(
                f"/api/surveys/{sid}/responses",
                json={
                    "answers": [
                        {"question_id": q1, "numeric_value": val},
                        {"question_id": q2["id"], "option_id": q2["options"][0]["id"]},
                    ]
                },
            ).status_code
            == 201
        )

    ov = client.get("/api/stats/overview", headers=alice).get_json()
    assert ov["total_surveys"] == 1
    assert ov["active_surveys"] == 1
    assert ov["total_participants"] == 2
    assert ov["total_votes"] == 4
    assert len(ov["recent_activity"]) == 3
    assert [e["type"] for e in ov["recent_activity"]] == [
        "response_received",
        "response_received",
        "survey_published",
    ]
    assert len(ov["latest_results"]) == 1
    assert ov["latest_results"][0]["overall_consensus_score"] == 60.0
    assert len(ov["participation_trend"]) >= 1


def test_public_stats_separates_demo_and_production(client):
    """GET /api/stats/public counts production and demo surveys/responses separately."""
    creator = _register(client, "pubstat@example.com", "Creator")

    # 1 production survey with 1 response
    prod_sid = client.post(
        "/api/surveys",
        headers=creator,
        json={"title": "Real Poll", "is_anonymous": True, "is_demo": False},
    ).get_json()["survey"]["id"]
    prod_q = client.post(
        f"/api/surveys/{prod_sid}/questions",
        headers=creator,
        json={
            "text": "Q",
            "question_type": "bipolar",
            "left_label": "L",
            "right_label": "R",
        },
    ).get_json()["question"]["id"]
    client.post(f"/api/surveys/{prod_sid}/publish", headers=creator)
    client.post(
        f"/api/surveys/{prod_sid}/responses",
        json={"answers": [{"question_id": prod_q, "numeric_value": 55}]},
    )

    # 1 demo survey with 2 responses
    demo_sid = client.post(
        "/api/surveys",
        headers=creator,
        json={"title": "Demo Poll", "is_anonymous": True, "is_demo": True},
    ).get_json()["survey"]["id"]
    demo_q = client.post(
        f"/api/surveys/{demo_sid}/questions",
        headers=creator,
        json={
            "text": "Demo Q",
            "question_type": "bipolar",
            "left_label": "A",
            "right_label": "B",
        },
    ).get_json()["question"]["id"]
    client.post(f"/api/surveys/{demo_sid}/publish", headers=creator)
    for val in [10, 90]:
        client.post(
            f"/api/surveys/{demo_sid}/responses",
            json={"answers": [{"question_id": demo_q, "numeric_value": val}]},
        )

    res = client.get("/api/stats/public")
    assert res.status_code == 200
    data = res.get_json()
    assert data["is_demo_separated"] is True
    assert data["production"]["surveys"] == 1
    assert data["production"]["responses"] == 1
    assert data["production"]["votes"] == 1
    assert data["demo"]["surveys"] == 1
    assert data["demo"]["responses"] == 2
    assert data["demo"]["votes"] == 2
    assert data["totals_including_demo"]["surveys"] == 2
    assert data["totals_including_demo"]["responses"] == 3
