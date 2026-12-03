"""Tests for Phase 3 Opinion Battle endpoint and arguments pagination."""

from datetime import datetime, timedelta, timezone

from backend.app.extensions import db
from backend.app.models.response import Response
from backend.app.models.vote import Vote


def _register(client, email, username="user"):
    r = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.get_json()['access_token']}"}


def _setup_survey(client, headers, is_blind=False):
    sid = client.post(
        "/api/surveys",
        headers=headers,
        json={"title": "Battle Poll", "is_anonymous": True, "is_blind": is_blind},
    ).get_json()["survey"]["id"]
    q_bip = client.post(
        f"/api/surveys/{sid}/questions",
        headers=headers,
        json={
            "text": "Remote vs Office",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
        },
    ).get_json()["question"]["id"]
    q_open = client.post(
        f"/api/surveys/{sid}/questions",
        headers=headers,
        json={"text": "Extra", "question_type": "open_ended", "is_required": False},
    ).get_json()["question"]["id"]
    assert client.post(f"/api/surveys/{sid}/publish", headers=headers).status_code == 200
    return sid, q_bip, q_open


def test_battle_zero_one_and_many_arguments_pagination(app, client):
    """Battle handles 0, 1, and many arguments, newest-first pagination, and close-call/tie."""
    creator = _register(client, "bat_c@example.com", "Creator")
    sid, q_bip, q_open = _setup_survey(client, creator)

    # Missing question_id or non-bipolar question_id -> 400
    assert client.get(f"/api/surveys/{sid}/battle").status_code == 400
    assert (
        client.get(f"/api/surveys/{sid}/battle?question_id={q_open}").status_code == 400
    )

    # 0 responses -> empty argument lists, strongest_represented_side is None
    r0 = client.get(f"/api/surveys/{sid}/battle?question_id={q_bip}").get_json()
    assert r0["total_voters"] == 0
    assert r0["side_a"]["arguments"] == []
    assert r0["side_b"]["arguments"] == []
    assert r0["strongest_represented_side"] is None

    # 1 voter on side_a with 1 argument, 1 voter at midpoint (excluded from sides)
    base_time = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    with app.app_context():
        r_left_1 = Response(
            survey_id=sid,
            participation_token_hash="bt1",
            submitted_at=base_time,
        )
        r_mid = Response(
            survey_id=sid,
            participation_token_hash="bt_mid",
            submitted_at=base_time + timedelta(minutes=1),
        )
        db.session.add_all([r_left_1, r_mid])
        db.session.flush()
        db.session.add_all(
            [
                Vote(
                    response_id=r_left_1.id,
                    question_id=q_bip,
                    numeric_value=20.0,
                    explanation="Oldest left argument",
                ),
                Vote(response_id=r_mid.id, question_id=q_bip, numeric_value=50.0),
            ]
        )
        db.session.commit()

    r1 = client.get(f"/api/surveys/{sid}/battle?question_id={q_bip}").get_json()
    assert r1["total_voters"] == 2
    assert r1["center_voters"] == 1
    assert r1["strongest_represented_side"] == "side_a"
    assert r1["side_a"]["argument_count"] == 1
    assert r1["side_b"]["arguments"] == []
    assert "user_id" not in r1["side_a"]["arguments"][0]

    # Add 2 more left arguments (newer) and 3 right votes without arguments -> tie!
    with app.app_context():
        for i in range(2):
            resp = Response(
                survey_id=sid,
                participation_token_hash=f"bt_l_{i}",
                submitted_at=base_time + timedelta(hours=i + 1),
            )
            db.session.add(resp)
            db.session.flush()
            db.session.add(
                Vote(
                    response_id=resp.id,
                    question_id=q_bip,
                    numeric_value=10.0 + i * 5,
                    explanation=f"Newer left arg {i}",
                )
            )
        for j in range(3):
            resp = Response(
                survey_id=sid,
                participation_token_hash=f"bt_r_{j}",
                submitted_at=base_time + timedelta(hours=j + 1),
            )
            db.session.add(resp)
            db.session.flush()
            db.session.add(
                Vote(
                    response_id=resp.id,
                    question_id=q_bip,
                    numeric_value=80.0 + j,
                    explanation=None,
                )
            )
        db.session.commit()

    r_tie = client.get(
        f"/api/surveys/{sid}/battle?question_id={q_bip}&page=1&per_page=2"
    ).get_json()
    assert r_tie["strongest_represented_side"] == "tie"
    assert r_tie["is_tie"] is True
    assert r_tie["is_close_call"] is True
    assert r_tie["side_a"]["argument_count"] == 3
    assert len(r_tie["side_a"]["arguments"]) == 2
    assert r_tie["side_a"]["arguments"][0]["explanation"] == "Newer left arg 1"
    assert r_tie["side_a"]["arguments"][1]["explanation"] == "Newer left arg 0"
    assert r_tie["side_b"]["argument_count"] == 0
    assert r_tie["side_b"]["arguments"] == []


def test_battle_blind_and_private_permissions(client):
    """Battle endpoint enforces blind and private survey access restrictions."""
    creator = _register(client, "bat_p_c@example.com", "Creator")
    other = _register(client, "bat_p_o@example.com", "Other")
    sid, q_bip, _ = _setup_survey(client, creator, is_blind=True)

    assert (
        client.get(
            f"/api/surveys/{sid}/battle?question_id={q_bip}", headers=other
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/surveys/{sid}/battle?question_id={q_bip}", headers=creator
        ).status_code
        == 200
    )
