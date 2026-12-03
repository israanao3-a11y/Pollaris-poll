"""Tests for Phase 4 survey waves and opinion evolution analytics."""

from datetime import datetime, timedelta, timezone


def _register(client, email, username="user"):
    r = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.get_json()['access_token']}"}


def test_evolution_single_wave_and_multi_wave_compatibility(client):
    """Waves copy questions, compute deltas across waves, and list incompatible questions."""
    creator = _register(client, "evo_c@example.com", "Creator")
    other = _register(client, "evo_o@example.com", "Other")
    now = datetime.now(timezone.utc)

    # Create Wave 1 (root) with 2 questions
    w1_id = client.post(
        "/api/surveys",
        headers=creator,
        json={
            "title": "Remote Pulse",
            "is_anonymous": True,
            "wave_label": "Wave 1",
            "start_date": (now - timedelta(days=30)).isoformat(),
            "end_date": (now + timedelta(days=5)).isoformat(),
        },
    ).get_json()["survey"]["id"]

    q1_w1 = client.post(
        f"/api/surveys/{w1_id}/questions",
        headers=creator,
        json={
            "text": "Remote preference",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
        },
    ).get_json()["question"]["id"]
    q2_w1 = client.post(
        f"/api/surveys/{w1_id}/questions",
        headers=creator,
        json={
            "text": "Scale question",
            "question_type": "bipolar",
            "left_label": "Low",
            "right_label": "High",
            "scale_min": 0,
            "scale_max": 100,
        },
    ).get_json()["question"]["id"]
    assert client.post(f"/api/surveys/{w1_id}/publish", headers=creator).status_code == 200

    # Single wave status
    single_evo = client.get(f"/api/surveys/{w1_id}/evolution").get_json()
    assert single_evo["status"] == "only_one_wave"
    assert single_evo["wave_count"] == 1

    # Non-creator cannot create a wave
    assert (
        client.post(
            f"/api/surveys/{w1_id}/waves",
            headers=other,
            json={"wave_label": "Hijack"},
        ).status_code
        == 403
    )

    # Vote in Wave 1: mean q1 = 20, mean q2 = 40
    for v1, v2 in [(10, 40), (30, 40)]:
        assert (
            client.post(
                f"/api/surveys/{w1_id}/responses",
                json={
                    "answers": [
                        {"question_id": q1_w1, "numeric_value": v1},
                        {"question_id": q2_w1, "numeric_value": v2},
                    ]
                },
            ).status_code
            == 201
        )

    # Create Wave 2
    w2_resp = client.post(
        f"/api/surveys/{w1_id}/waves",
        headers=creator,
        json={
            "wave_label": "Wave 2",
            "start_date": (now - timedelta(days=1)).isoformat(),
            "end_date": (now + timedelta(days=10)).isoformat(),
        },
    )
    assert w2_resp.status_code == 201
    w2 = w2_resp.get_json()["survey"]
    w2_id = w2["id"]
    assert w2["parent_survey_id"] == w1_id
    assert len(w2["questions"]) == 2

    q1_w2 = w2["questions"][0]["id"]
    q2_w2 = w2["questions"][1]["id"]

    # Modify q2's scale_max in Wave 2 before publishing so it becomes incompatible
    assert (
        client.put(
            f"/api/questions/{q2_w2}",
            headers=creator,
            json={"scale_min": 0, "scale_max": 10},
        ).status_code
        == 200
    )
    assert client.post(f"/api/surveys/{w2_id}/publish", headers=creator).status_code == 200

    # Vote in Wave 2: 3 responses, q1 = [60, 80, 70] -> mean 70 (+50 delta from Wave 1!)
    for v1, v2 in [(60, 5), (80, 6), (70, 7)]:
        assert (
            client.post(
                f"/api/surveys/{w2_id}/responses",
                json={
                    "answers": [
                        {"question_id": q1_w2, "numeric_value": v1},
                        {"question_id": q2_w2, "numeric_value": v2},
                    ]
                },
            ).status_code
            == 201
        )

    evo = client.get(f"/api/surveys/{w2_id}/evolution").get_json()
    assert evo["status"] == "ok"
    assert evo["wave_count"] == 2
    assert evo["root_survey_id"] == w1_id

    # Participation evolution
    assert [p["response_count"] for p in evo["participation_evolution"]] == [2, 3]
    assert evo["participation_evolution"][1]["delta_from_previous"] == 1

    # Question 1 compatible, Question 2 excluded due to scale mismatch
    assert len(evo["questions"]) == 1
    q_evo = evo["questions"][0]
    assert q_evo["waves"][0]["mean"] == 20.0
    assert q_evo["waves"][1]["mean"] == 70.0
    assert q_evo["deltas"][0]["mean_delta"] == 50.0
    assert q_evo["deltas"][0]["n_delta"] == 1

    assert len(evo["excluded"]) == 1
    assert "Scale mismatch" in evo["excluded"][0]["reason"]


def test_evolution_blind_and_private_permissions(client):
    """Evolution enforces blind and private access controls."""
    creator = _register(client, "evop_c@example.com", "Creator")
    other = _register(client, "evop_o@example.com", "Other")
    sid = client.post(
        "/api/surveys",
        headers=creator,
        json={"title": "Blind Evo", "is_blind": True},
    ).get_json()["survey"]["id"]
    client.post(
        f"/api/surveys/{sid}/questions",
        headers=creator,
        json={
            "text": "Q",
            "question_type": "bipolar",
            "left_label": "L",
            "right_label": "R",
        },
    )
    client.post(f"/api/surveys/{sid}/publish", headers=creator)

    assert client.get(f"/api/surveys/{sid}/evolution", headers=other).status_code == 403
    assert client.get(f"/api/surveys/{sid}/evolution", headers=creator).status_code == 200
