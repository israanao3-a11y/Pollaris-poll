"""Tests for Phase 5 voting engine: bipolar, ranking, open-ended, tokens, and duplicates."""

from datetime import datetime, timedelta, timezone
from sqlalchemy.exc import IntegrityError

from backend.app.extensions import db
from backend.app.models.response import Response
from backend.app.models.vote import Vote
from backend.app.services.voting_service import hash_participation_token


def _register_and_headers(client, email, username="user"):
    resp = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.get_json()['access_token']}"}


def _create_published_bipolar_survey(
    client,
    headers,
    scale_min=0,
    scale_max=100,
    is_anonymous=False,
    start_date=None,
    end_date=None,
):
    payload = {"title": "Bipolar Spectrum Poll", "is_anonymous": is_anonymous}
    if start_date is not None:
        payload["start_date"] = start_date.isoformat()
    if end_date is not None:
        payload["end_date"] = end_date.isoformat()

    survey_id = client.post("/api/surveys", headers=headers, json=payload).get_json()[
        "survey"
    ]["id"]
    q_resp = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=headers,
        json={
            "text": "Remote vs Office",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
            "scale_min": scale_min,
            "scale_max": scale_max,
        },
    )
    q_id = q_resp.get_json()["question"]["id"]
    pub = client.post(f"/api/surveys/{survey_id}/publish", headers=headers)
    assert pub.status_code == 200
    return survey_id, q_id


def test_bipolar_values_boundaries_and_custom_scale(client):
    """Bipolar accepts 0, 50, 100 and custom scales; rejects negative, >100, and non-numeric."""
    creator = _register_and_headers(client, "creator@example.com", "Creator")
    survey_id, q_id = _create_published_bipolar_survey(client, creator)

    # Test 0, 50, 100 with distinct users
    for idx, val in enumerate([0, 50, 100]):
        voter = _register_and_headers(client, f"voter{idx}@example.com", f"Voter{idx}")
        r = client.post(
            f"/api/surveys/{survey_id}/responses",
            headers=voter,
            json={
                "answers": [
                    {
                        "question_id": q_id,
                        "numeric_value": val,
                        "explanation": f"Choice {val}",
                    }
                ]
            },
        )
        assert r.status_code == 201

    # Negative, above 100, non-numeric, boolean all rejected with 400
    bad_voter = _register_and_headers(client, "bad@example.com", "BadVoter")
    for bad_val in [-1, 101, "fifty", True, None]:
        r = client.post(
            f"/api/surveys/{survey_id}/responses",
            headers=bad_voter,
            json={"answers": [{"question_id": q_id, "numeric_value": bad_val}]},
        )
        assert r.status_code == 400

    # Custom scale (-10 to 10)
    custom_survey, custom_q = _create_published_bipolar_survey(
        client, creator, scale_min=-10, scale_max=10
    )
    assert (
        client.post(
            f"/api/surveys/{custom_survey}/responses",
            headers=bad_voter,
            json={"answers": [{"question_id": custom_q, "numeric_value": 11}]},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/surveys/{custom_survey}/responses",
            headers=bad_voter,
            json={"answers": [{"question_id": custom_q, "numeric_value": -5}]},
        ).status_code
        == 201
    )


def test_ranking_permutation_and_all_question_types(client):
    """Ranking enforces full 1..N permutations; multiple_choice, yes_no, open_ended store cleanly."""
    creator = _register_and_headers(client, "rank@example.com", "Ranker")
    survey_id = client.post(
        "/api/surveys", headers=creator, json={"title": "Full Types Poll"}
    ).get_json()["survey"]["id"]

    q_rank = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=creator,
        json={
            "text": "Rank priorities",
            "question_type": "ranking",
            "options": ["Speed", "Quality", "Cost"],
        },
    ).get_json()["question"]
    opt_ids = [o["id"] for o in q_rank["options"]]

    q_mc = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=creator,
        json={
            "text": "Select tools",
            "question_type": "multiple_choice",
            "options": ["Flask", "Django"],
        },
    ).get_json()["question"]

    q_yn = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=creator,
        json={"text": "Satisfied?", "question_type": "yes_no"},
    ).get_json()["question"]

    q_open = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=creator,
        json={"text": "Comments?", "question_type": "open_ended"},
    ).get_json()["question"]

    assert client.post(f"/api/surveys/{survey_id}/publish", headers=creator).status_code == 200

    voter = _register_and_headers(client, "v_all@example.com", "VoterAll")

    # Missing required answer -> 400
    missing = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={"answers": [{"question_id": q_open["id"], "text_value": "Hello"}]},
    )
    assert missing.status_code == 400

    # Invalid ranking: duplicate rank
    bad_rank_dup = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={
            "answers": [
                {
                    "question_id": q_rank["id"],
                    "rankings": [
                        {"option_id": opt_ids[0], "rank": 1},
                        {"option_id": opt_ids[1], "rank": 1},
                        {"option_id": opt_ids[2], "rank": 3},
                    ],
                },
                {"question_id": q_mc["id"], "option_ids": [q_mc["options"][0]["id"]]},
                {"question_id": q_yn["id"], "option_id": q_yn["options"][0]["id"]},
                {"question_id": q_open["id"], "text_value": "Great"},
            ]
        },
    )
    assert bad_rank_dup.status_code == 400

    # Invalid ranking: incomplete permutation (missing option)
    bad_rank_partial = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={
            "answers": [
                {"question_id": q_rank["id"], "option_ids": [opt_ids[0], opt_ids[1]]},
                {"question_id": q_mc["id"], "option_ids": [q_mc["options"][0]["id"]]},
                {"question_id": q_yn["id"], "option_id": q_yn["options"][0]["id"]},
                {"question_id": q_open["id"], "text_value": "Great"},
            ]
        },
    )
    assert bad_rank_partial.status_code == 400

    # Whitespace-only open_ended rejected
    bad_open = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={
            "answers": [
                {"question_id": q_rank["id"], "option_ids": [opt_ids[2], opt_ids[0], opt_ids[1]]},
                {"question_id": q_mc["id"], "option_ids": [q_mc["options"][0]["id"], q_mc["options"][1]["id"]]},
                {"question_id": q_yn["id"], "option_id": q_yn["options"][0]["id"]},
                {"question_id": q_open["id"], "text_value": "   "},
            ]
        },
    )
    assert bad_open.status_code == 400

    # Unknown question_id rejected
    bad_qid = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={
            "answers": [
                {"question_id": 999999, "text_value": "Oops"},
            ]
        },
    )
    assert bad_qid.status_code == 400

    # Valid full submission
    ok = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={
            "answers": [
                {"question_id": q_rank["id"], "option_ids": [opt_ids[2], opt_ids[0], opt_ids[1]]},
                {"question_id": q_mc["id"], "option_ids": [q_mc["options"][0]["id"], q_mc["options"][1]["id"]]},
                {"question_id": q_yn["id"], "option_id": q_yn["options"][0]["id"]},
                {"question_id": q_open["id"], "text_value": "  Thoughtful feedback  "},
            ]
        },
    )
    assert ok.status_code == 201
    # 3 ranking votes + 2 mc votes + 1 yes_no vote + 1 open_ended vote = 7 votes
    assert ok.get_json()["vote_count"] == 7

    # Verify stripped open_ended text_value in DB
    open_vote = Vote.query.filter_by(question_id=q_open["id"]).first()
    assert open_vote.text_value == "Thoughtful feedback"


def test_duplicate_participation_logged_in_and_race_condition(client):
    """Logged-in user duplicate vote returns 409; participation-status tracks state."""
    creator = _register_and_headers(client, "c_dup@example.com", "Creator")
    survey_id, q_id = _create_published_bipolar_survey(client, creator)

    voter = _register_and_headers(client, "v_dup@example.com", "Voter")

    status_before = client.get(
        f"/api/surveys/{survey_id}/participation-status", headers=voter
    )
    assert status_before.status_code == 200
    assert status_before.get_json()["has_participated"] is False

    first = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={"answers": [{"question_id": q_id, "numeric_value": 65}]},
    )
    assert first.status_code == 201

    status_after = client.get(
        f"/api/surveys/{survey_id}/participation-status", headers=voter
    )
    assert status_after.get_json()["has_participated"] is True

    second = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={"answers": [{"question_id": q_id, "numeric_value": 70}]},
    )
    assert second.status_code == 409
    assert second.get_json()["error"]["code"] == "CONFLICT"


def test_duplicate_race_condition_handled_with_409(app, client, monkeypatch):
    """Concurrent IntegrityError during commit is caught and returns 409 Conflict."""
    creator = _register_and_headers(client, "race_c@example.com", "Creator")
    survey_id, q_id = _create_published_bipolar_survey(client, creator)
    voter = _register_and_headers(client, "race_v@example.com", "Voter")

    original_commit = db.session.commit

    def fail_once_with_integrity_error():
        db.session.rollback()
        raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed"))

    monkeypatch.setattr(db.session, "commit", fail_once_with_integrity_error)
    resp = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=voter,
        json={"answers": [{"question_id": q_id, "numeric_value": 50}]},
    )
    monkeypatch.setattr(db.session, "commit", original_commit)

    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "CONFLICT"


def test_anonymous_survey_token_flow_and_duplicate_prevention(client):
    """Anonymous survey stores SHA-256 hash, returns raw token once, and blocks reuse."""
    creator = _register_and_headers(client, "anon_c@example.com", "Creator")
    survey_id, q_id = _create_published_bipolar_survey(
        client, creator, is_anonymous=True
    )

    # First anonymous submission (even if authenticated user submits, user_id is NULL)
    first = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers=creator,
        json={"answers": [{"question_id": q_id, "numeric_value": 25}]},
    )
    assert first.status_code == 201
    body = first.get_json()
    raw_token = body["participation_token"]
    assert raw_token
    assert body["response"]["user_id"] is None

    # Verify DB stores SHA-256 hash, not raw token
    stored_resp = db.session.get(Response, body["response"]["id"])
    assert stored_resp.user_id is None
    assert stored_resp.participation_token_hash == hash_participation_token(raw_token)
    assert stored_resp.participation_token_hash != raw_token

    # Participation status without token -> False
    no_tok_status = client.get(f"/api/surveys/{survey_id}/participation-status")
    assert no_tok_status.get_json()["has_participated"] is False

    # Participation status with token -> True
    with_tok_status = client.get(
        f"/api/surveys/{survey_id}/participation-status",
        headers={"X-Participation-Token": raw_token},
    )
    assert with_tok_status.get_json()["has_participated"] is True

    # Resubmission with same token -> 409
    dup = client.post(
        f"/api/surveys/{survey_id}/responses",
        headers={"X-Participation-Token": raw_token},
        json={"answers": [{"question_id": q_id, "numeric_value": 80}]},
    )
    assert dup.status_code == 409


def test_draft_not_started_expired_and_closed_surveys_reject_votes(client):
    """Draft, not-started, expired, and closed surveys return 4xx errors on vote."""
    creator = _register_and_headers(client, "time_c@example.com", "Creator")
    voter = _register_and_headers(client, "time_v@example.com", "Voter")
    now = datetime.now(timezone.utc)

    # Draft survey
    draft_s = client.post(
        "/api/surveys", headers=creator, json={"title": "Draft Poll"}
    ).get_json()["survey"]["id"]
    draft_q = client.post(
        f"/api/surveys/{draft_s}/questions",
        headers=creator,
        json={
            "text": "Q",
            "question_type": "bipolar",
            "left_label": "L",
            "right_label": "R",
        },
    ).get_json()["question"]["id"]
    assert (
        client.post(
            f"/api/surveys/{draft_s}/responses",
            headers=voter,
            json={"answers": [{"question_id": draft_q, "numeric_value": 50}]},
        ).status_code
        == 400
    )

    # Not started survey
    future_s, future_q = _create_published_bipolar_survey(
        client,
        creator,
        start_date=now + timedelta(hours=2),
        end_date=now + timedelta(days=1),
    )
    r_future = client.post(
        f"/api/surveys/{future_s}/responses",
        headers=voter,
        json={"answers": [{"question_id": future_q, "numeric_value": 50}]},
    )
    assert r_future.status_code == 400
    assert r_future.get_json()["error"]["code"] == "SURVEY_NOT_STARTED"

    # Expired survey
    past_s, past_q = _create_published_bipolar_survey(
        client,
        creator,
        start_date=now - timedelta(days=2),
        end_date=now - timedelta(hours=1),
    )
    r_past = client.post(
        f"/api/surveys/{past_s}/responses",
        headers=voter,
        json={"answers": [{"question_id": past_q, "numeric_value": 50}]},
    )
    assert r_past.status_code == 400
    assert r_past.get_json()["error"]["code"] == "SURVEY_EXPIRED"

    # Closed survey
    closed_s, closed_q = _create_published_bipolar_survey(client, creator)
    client.post(f"/api/surveys/{closed_s}/close", headers=creator)
    r_closed = client.post(
        f"/api/surveys/{closed_s}/responses",
        headers=voter,
        json={"answers": [{"question_id": closed_q, "numeric_value": 50}]},
    )
    assert r_closed.status_code == 400
    assert r_closed.get_json()["error"]["code"] == "SURVEY_CLOSED"
