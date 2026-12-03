"""Tests for Phase 4 surveys and questions CRUD, permissions, lifecycle, and filters."""

from datetime import datetime, timedelta, timezone

from backend.app.config import YES_NO_OPTION_NO, YES_NO_OPTION_YES
from backend.app.extensions import db
from backend.app.models.response import Response


def _register_and_headers(client, email, username="user"):
    resp = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert resp.status_code == 201
    token = resp.get_json()["access_token"]
    user_id = resp.get_json()["user"]["id"]
    return {"Authorization": f"Bearer {token}"}, user_id


def test_survey_crud_permissions_and_private_protection(client):
    """Creators manage their surveys; private surveys are hidden from non-creators."""
    alice_headers, _ = _register_and_headers(client, "alice@example.com", "Alice")
    bob_headers, _ = _register_and_headers(client, "bob@example.com", "Bob")

    create_resp = client.post(
        "/api/surveys",
        headers=alice_headers,
        json={
            "title": "Secret Roadmap",
            "description": "Internal poll",
            "category": "Tech",
            "visibility": "private",
            "is_blind": True,
        },
    )
    assert create_resp.status_code == 201
    survey = create_resp.get_json()["survey"]
    survey_id = survey["id"]
    assert survey["status"] == "draft"
    assert survey["is_blind"] is True

    # Creator can view private/draft survey
    assert client.get(f"/api/surveys/{survey_id}", headers=alice_headers).status_code == 200

    # Other user and anonymous caller cannot view private survey
    assert client.get(f"/api/surveys/{survey_id}", headers=bob_headers).status_code == 403
    assert client.get(f"/api/surveys/{survey_id}").status_code == 403

    # Other user cannot update, publish, close, or delete
    assert (
        client.put(
            f"/api/surveys/{survey_id}",
            headers=bob_headers,
            json={"title": "Hijacked"},
        ).status_code
        == 403
    )
    assert client.post(f"/api/surveys/{survey_id}/publish", headers=bob_headers).status_code == 403
    assert client.delete(f"/api/surveys/{survey_id}", headers=bob_headers).status_code == 403

    # Creator can update and delete
    upd = client.put(
        f"/api/surveys/{survey_id}",
        headers=alice_headers,
        json={"title": "Updated Roadmap"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["survey"]["title"] == "Updated Roadmap"

    # Creator sees it in /api/users/me/surveys
    mine = client.get("/api/users/me/surveys", headers=alice_headers)
    assert mine.status_code == 200
    assert len(mine.get_json()["surveys"]) == 1

    assert client.delete(f"/api/surveys/{survey_id}", headers=alice_headers).status_code == 200
    assert client.get(f"/api/surveys/{survey_id}", headers=alice_headers).status_code == 404


def test_survey_date_validation(client):
    """Creating or updating a survey with end_date <= start_date returns 400."""
    headers, _ = _register_and_headers(client, "dates@example.com", "Dates")
    now = datetime.now(timezone.utc)
    bad = client.post(
        "/api/surveys",
        headers=headers,
        json={
            "title": "Bad Dates",
            "start_date": now.isoformat(),
            "end_date": (now - timedelta(hours=1)).isoformat(),
        },
    )
    assert bad.status_code == 400


def test_publish_rules_and_question_type_validation(client):
    """Publishing requires >= 1 valid question; published question_type is immutable."""
    headers, _ = _register_and_headers(client, "pub@example.com", "Publisher")
    s_resp = client.post(
        "/api/surveys",
        headers=headers,
        json={"title": "Hybrid Work Poll", "category": "Work"},
    )
    survey_id = s_resp.get_json()["survey"]["id"]

    # Cannot publish with 0 questions
    empty_pub = client.post(f"/api/surveys/{survey_id}/publish", headers=headers)
    assert empty_pub.status_code == 400

    # Invalid bipolar (missing right_label)
    bad_bipolar = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=headers,
        json={"text": "Work?", "question_type": "bipolar", "left_label": "Remote"},
    )
    assert bad_bipolar.status_code == 400

    # Invalid bipolar (scale_min >= scale_max)
    bad_scale = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=headers,
        json={
            "text": "Work?",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
            "scale_min": 50,
            "scale_max": 50,
        },
    )
    assert bad_scale.status_code == 400

    # Invalid multiple_choice (< 2 options)
    bad_mc = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=headers,
        json={
            "text": "Favorite tool?",
            "question_type": "multiple_choice",
            "options": ["Only one"],
        },
    )
    assert bad_mc.status_code == 400

    # Valid bipolar question
    q1 = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=headers,
        json={
            "text": "Where do you prefer working?",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
        },
    )
    assert q1.status_code == 201
    q1_id = q1.get_json()["question"]["id"]

    # Valid yes_no auto-creates Oui / Non
    q2 = client.post(
        f"/api/surveys/{survey_id}/questions",
        headers=headers,
        json={"text": "Do you recommend this?", "question_type": "yes_no"},
    )
    assert q2.status_code == 201
    q2_data = q2.get_json()["question"]
    assert [opt["text"] for opt in q2_data["options"]] == [
        YES_NO_OPTION_YES,
        YES_NO_OPTION_NO,
    ]
    q2_id = q2_data["id"]

    # Reorder questions
    reorder = client.put(
        f"/api/surveys/{survey_id}/questions/reorder",
        headers=headers,
        json={"question_ids": [q2_id, q1_id]},
    )
    assert reorder.status_code == 200
    assert [q["id"] for q in reorder.get_json()["questions"]] == [q2_id, q1_id]

    # Publish succeeds now
    pub = client.post(f"/api/surveys/{survey_id}/publish", headers=headers)
    assert pub.status_code == 200
    assert pub.get_json()["survey"]["status"] == "published"

    # Cannot change question_type after publishing
    type_change = client.put(
        f"/api/questions/{q1_id}",
        headers=headers,
        json={"question_type": "open_ended"},
    )
    assert type_change.status_code == 400

    # Close survey
    close_resp = client.post(f"/api/surveys/{survey_id}/close", headers=headers)
    assert close_resp.status_code == 200
    assert close_resp.get_json()["survey"]["status"] == "closed"


def test_public_listing_filters_sort_and_pagination(app, client):
    """GET /api/surveys filters public/published surveys, searches, sorts, and paginates."""
    headers, _ = _register_and_headers(client, "list@example.com", "Lister")

    def make_published(title, category, visibility="public", close_it=False):
        s = client.post(
            "/api/surveys",
            headers=headers,
            json={"title": title, "category": category, "visibility": visibility},
        ).get_json()["survey"]
        client.post(
            f"/api/surveys/{s['id']}/questions",
            headers=headers,
            json={
                "text": "Q1",
                "question_type": "bipolar",
                "left_label": "A",
                "right_label": "B",
            },
        )
        client.post(f"/api/surveys/{s['id']}/publish", headers=headers)
        if close_it:
            client.post(f"/api/surveys/{s['id']}/close", headers=headers)
        return s["id"]

    s1 = make_published("Remote vs Office", "Work")
    s2 = make_published("AI Adoption", "Tech")
    make_published("Private Poll", "Tech", visibility="private")
    make_published("Closed Tech Poll", "Tech", close_it=True)
    # Also create an unpublished draft
    client.post("/api/surveys", headers=headers, json={"title": "Draft Poll", "category": "Tech"})

    # Add 2 responses to s1 so s1 is more popular than s2
    with app.app_context():
        db.session.add_all(
            [
                Response(survey_id=s1, participation_token_hash="tok1"),
                Response(survey_id=s1, participation_token_hash="tok2"),
                Response(survey_id=s2, participation_token_hash="tok3"),
            ]
        )
        db.session.commit()

    # Default listing: only public & published (s1 and s2)
    default_list = client.get("/api/surveys")
    assert default_list.status_code == 200
    body = default_list.get_json()
    assert body["pagination"]["total"] == 2
    assert {s["id"] for s in body["surveys"]} == {s1, s2}

    # Popular sort puts s1 (2 responses) before s2 (1 response)
    pop = client.get("/api/surveys?sort=popular").get_json()
    assert [s["id"] for s in pop["surveys"]] == [s1, s2]
    assert pop["surveys"][0]["response_count"] == 2

    # Category + search filter
    filtered = client.get("/api/surveys?category=Tech&search=Adoption").get_json()
    assert len(filtered["surveys"]) == 1
    assert filtered["surveys"][0]["id"] == s2

    # Explicit status=closed filter returns closed public survey
    closed_list = client.get("/api/surveys?status=closed").get_json()
    assert len(closed_list["surveys"]) == 1
    assert closed_list["surveys"][0]["title"] == "Closed Tech Poll"

    # Draft filter never exposes drafts publicly
    draft_list = client.get("/api/surveys?status=draft").get_json()
    assert draft_list["surveys"] == []

    # Pagination
    paged = client.get("/api/surveys?page=1&per_page=1").get_json()
    assert len(paged["surveys"]) == 1
    assert paged["pagination"]["pages"] == 2
