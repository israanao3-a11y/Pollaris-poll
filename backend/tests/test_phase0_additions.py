"""Tests for Phase 0 additions: published_at, ActivityEvent, and extended overview stats."""

from datetime import timedelta

from backend.app.config import (
    ACTIVITY_PASSPORT_GENERATED,
    ACTIVITY_RESPONSE_RECEIVED,
    ACTIVITY_SURVEY_CLOSED,
    ACTIVITY_SURVEY_PUBLISHED,
)
from backend.app.extensions import db
from backend.app.models.activity_event import ActivityEvent
from backend.app.models.response import Response
from backend.app.models.vote import Vote
from backend.app.utils.time import utcnow


def _register(client, email, username="user"):
    r = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.get_json()['access_token']}"}


def test_published_at_and_activity_events_lifecycle(client):
    """published_at and ActivityEvent rows are recorded across lifecycle and passport actions."""
    creator = _register(client, "p0_c@example.com", "Creator")

    s_resp = client.post(
        "/api/surveys",
        headers=creator,
        json={"title": "Phase 0 Poll", "is_anonymous": True},
    )
    sid = s_resp.get_json()["survey"]["id"]
    assert s_resp.get_json()["survey"]["published_at"] is None

    qid = client.post(
        f"/api/surveys/{sid}/questions",
        headers=creator,
        json={
            "text": "Remote vs Office",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
        },
    ).get_json()["question"]["id"]

    # Publish logs survey_published and sets published_at
    pub = client.post(f"/api/surveys/{sid}/publish", headers=creator)
    assert pub.status_code == 200
    assert pub.get_json()["survey"]["published_at"] is not None

    # Vote logs response_received
    assert (
        client.post(
            f"/api/surveys/{sid}/responses",
            json={"answers": [{"question_id": qid, "numeric_value": 60}]},
        ).status_code
        == 201
    )

    # Passport logs decision_passport_generated
    assert (
        client.get(f"/api/surveys/{sid}/decision-passport", headers=creator).status_code
        == 200
    )

    # Close logs survey_closed
    assert client.post(f"/api/surveys/{sid}/close", headers=creator).status_code == 200

    events = ActivityEvent.query.filter_by(survey_id=sid).order_by(ActivityEvent.id).all()
    assert [e.type for e in events] == [
        ACTIVITY_SURVEY_PUBLISHED,
        ACTIVITY_RESPONSE_RECEIVED,
        ACTIVITY_PASSPORT_GENERATED,
        ACTIVITY_SURVEY_CLOSED,
    ]


def test_overview_engagement_rate_weekly_change_and_weekdays(app, client):
    """Overview computes engagement_rate, votes_change_week_pct, and Mon-Sun weekday series."""
    creator = _register(client, "p0_ov@example.com", "Creator")

    # 2 published surveys: s1 gets votes, s2 gets none -> engagement_rate = 50.0%
    def make_survey(title):
        sid = client.post(
            "/api/surveys",
            headers=creator,
            json={"title": title, "is_anonymous": True},
        ).get_json()["survey"]["id"]
        qid = client.post(
            f"/api/surveys/{sid}/questions",
            headers=creator,
            json={
                "text": "Q",
                "question_type": "bipolar",
                "left_label": "L",
                "right_label": "R",
            },
        ).get_json()["question"]["id"]
        client.post(f"/api/surveys/{sid}/publish", headers=creator)
        return sid, qid

    s1, q1 = make_survey("Poll 1")
    make_survey("Poll 2")

    # 2 current-week votes -> previous period has 0 -> votes_change_week_pct is None
    for val in [20, 80]:
        client.post(
            f"/api/surveys/{s1}/responses",
            json={"answers": [{"question_id": q1, "numeric_value": val}]},
        )

    ov1 = client.get("/api/stats/overview", headers=creator).get_json()
    assert ov1["engagement_rate"] == 50.0
    assert ov1["votes_change_week_pct"] is None
    assert [d["label"] for d in ov1["votes_per_weekday"]] == [
        "Lun",
        "Mar",
        "Mer",
        "Jeu",
        "Ven",
        "Sam",
        "Dim",
    ]
    assert sum(d["votes"] for d in ov1["votes_per_weekday"]) == 2
    assert len(ov1["recent_activity"]) >= 4
    assert "seconds_ago" in ov1["recent_activity"][0]

    # Insert 1 vote 10 days ago (previous 7-day window) -> 2 vs 1 = +100.0%
    with app.app_context():
        prev_resp = Response(
            survey_id=s1,
            participation_token_hash="prev_week_tok",
            submitted_at=utcnow() - timedelta(days=10),
        )
        db.session.add(prev_resp)
        db.session.flush()
        db.session.add(Vote(response_id=prev_resp.id, question_id=q1, numeric_value=50.0))
        db.session.commit()

    ov2 = client.get("/api/stats/overview", headers=creator).get_json()
    assert ov2["votes_change_week_pct"] == 100.0
    assert client.get("/api/stats/public").get_json()["users"] == 1
