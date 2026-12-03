"""Tests for Phase 1 analytics service and GET /api/surveys/<id>/results."""

from datetime import datetime, timezone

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


def _create_full_survey(client, headers, is_blind=False, visibility="public"):
    s = client.post(
        "/api/surveys",
        headers=headers,
        json={
            "title": "Analytics Survey",
            "category": "Tech",
            "is_blind": is_blind,
            "visibility": visibility,
            "is_anonymous": True,
        },
    ).get_json()["survey"]
    sid = s["id"]

    q_bipolar = client.post(
        f"/api/surveys/{sid}/questions",
        headers=headers,
        json={
            "text": "Remote vs Office",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
            "scale_min": 0,
            "scale_max": 100,
        },
    ).get_json()["question"]

    q_mc = client.post(
        f"/api/surveys/{sid}/questions",
        headers=headers,
        json={
            "text": "Frameworks",
            "question_type": "multiple_choice",
            "options": ["Flask", "FastAPI", "Django"],
        },
    ).get_json()["question"]

    q_yn = client.post(
        f"/api/surveys/{sid}/questions",
        headers=headers,
        json={"text": "Satisfied?", "question_type": "yes_no"},
    ).get_json()["question"]

    q_rank = client.post(
        f"/api/surveys/{sid}/questions",
        headers=headers,
        json={
            "text": "Priorities",
            "question_type": "ranking",
            "options": ["Speed", "Quality", "Cost"],
        },
    ).get_json()["question"]

    q_open = client.post(
        f"/api/surveys/{sid}/questions",
        headers=headers,
        json={"text": "Feedback", "question_type": "open_ended"},
    ).get_json()["question"]

    assert client.post(f"/api/surveys/{sid}/publish", headers=headers).status_code == 200
    return sid, q_bipolar, q_mc, q_yn, q_rank, q_open


def test_results_zero_and_single_response_edge_cases(client):
    """0 and 1 responses compute safely with no division by zero."""
    creator = _register(client, "zero_c@example.com", "Creator")
    sid, q_bip, q_mc, q_yn, q_rank, q_open = _create_full_survey(client, creator)

    # 0 responses
    r0 = client.get(f"/api/surveys/{sid}/results")
    assert r0.status_code == 200
    data0 = r0.get_json()
    assert data0["total_responses"] == 0
    assert data0["participation_over_time"] == []
    bip0 = data0["questions"][0]["stats"]
    assert bip0["n"] == 0
    assert bip0["mean"] is None
    assert len(bip0["histogram"]) == 10
    assert all(b["count"] == 0 for b in bip0["histogram"])
    assert data0["questions"][1]["stats"]["most_selected"] == []
    assert data0["questions"][3]["stats"]["options"][0]["average_rank"] is None

    # 1 response exactly at midpoint (50 -> center)
    submit = client.post(
        f"/api/surveys/{sid}/responses",
        json={
            "answers": [
                {"question_id": q_bip["id"], "numeric_value": 50},
                {"question_id": q_mc["id"], "option_ids": [q_mc["options"][0]["id"]]},
                {"question_id": q_yn["id"], "option_id": q_yn["options"][0]["id"]},
                {
                    "question_id": q_rank["id"],
                    "option_ids": [o["id"] for o in q_rank["options"]],
                },
                {"question_id": q_open["id"], "text_value": "Single feedback"},
            ]
        },
    )
    assert submit.status_code == 201

    r1 = client.get(f"/api/surveys/{sid}/results").get_json()
    assert r1["total_responses"] == 1
    bip1 = r1["questions"][0]["stats"]
    assert bip1["n"] == 1
    assert bip1["mean"] == 50.0
    assert bip1["median"] == 50.0
    assert bip1["std_dev"] == 0.0
    assert bip1["distribution"] == {
        "left_count": 0,
        "center_count": 1,
        "right_count": 0,
        "left_percentage": 0.0,
        "center_percentage": 100.0,
        "right_percentage": 0.0,
    }


def test_results_full_aggregation_ties_stopwords_and_corrupt_data_guard(app, client):
    """All question types aggregate accurately; invalid out-of-range DB rows are excluded."""
    creator = _register(client, "agg_c@example.com", "Creator")
    sid, q_bip, q_mc, q_yn, q_rank, q_open = _create_full_survey(client, creator)

    mc_opts = [o["id"] for o in q_mc["options"]]
    yn_opts = [o["id"] for o in q_yn["options"]]
    rank_opts = [o["id"] for o in q_rank["options"]]

    submissions = [
        (10, [mc_opts[0]], yn_opts[0], [rank_opts[0], rank_opts[1], rank_opts[2]], "The remote team is très flexible and fast"),
        (50, [mc_opts[1]], yn_opts[1], [rank_opts[1], rank_opts[0], rank_opts[2]], "Flexible work avec remote collaboration"),
        (90, [mc_opts[0], mc_opts[1]], yn_opts[0], [rank_opts[0], rank_opts[2], rank_opts[1]], "Collaboration and quality"),
    ]
    for val, mc_sel, yn_sel, rk_order, open_txt in submissions:
        resp = client.post(
            f"/api/surveys/{sid}/responses",
            json={
                "answers": [
                    {"question_id": q_bip["id"], "numeric_value": val},
                    {"question_id": q_mc["id"], "option_ids": mc_sel},
                    {"question_id": q_yn["id"], "option_id": yn_sel},
                    {"question_id": q_rank["id"], "option_ids": rk_order},
                    {"question_id": q_open["id"], "text_value": open_txt},
                ]
            },
        )
        assert resp.status_code == 201

    # Insert corrupt out-of-range vote directly in DB to ensure analytics ignores it
    with app.app_context():
        corrupt_resp = Response(
            survey_id=sid,
            participation_token_hash="corrupt_tok",
            submitted_at=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
        )
        db.session.add(corrupt_resp)
        db.session.flush()
        db.session.add(Vote(response_id=corrupt_resp.id, question_id=q_bip["id"], numeric_value=999.0))
        db.session.commit()

    res = client.get(f"/api/surveys/{sid}/results")
    assert res.status_code == 200
    data = res.get_json()

    # Bipolar: valid values [10, 50, 90] (999 excluded!)
    bip = data["questions"][0]["stats"]
    assert bip["n"] == 3
    assert bip["mean"] == 50.0
    assert bip["median"] == 50.0
    assert bip["min"] == 10.0
    assert bip["max"] == 90.0
    assert bip["distribution"]["left_count"] == 1
    assert bip["distribution"]["center_count"] == 1
    assert bip["distribution"]["right_count"] == 1
    assert sum(b["count"] for b in bip["histogram"]) == 3

    # Multiple choice: Flask (2) and FastAPI (2) are tied for most_selected
    mc = data["questions"][1]["stats"]
    assert mc["is_tie"] is True
    assert {o["text"] for o in mc["most_selected"]} == {"Flask", "FastAPI"}

    # Yes/No: Oui (2) beats Non (1)
    yn = data["questions"][2]["stats"]
    assert yn["is_tie"] is False
    assert yn["most_selected"][0]["text"] == "Oui"

    # Ranking: Speed (ranks 1, 2, 1 -> avg 1.33) is #1 priority
    rk = data["questions"][3]["stats"]
    assert rk["priority_order"][0]["text"] == "Speed"
    assert rk["priority_order"][0]["average_rank"] == 1.33

    # Open-ended: no user_id exposed, stopwords ("the", "très", "and", "avec") excluded
    oe = data["questions"][4]["stats"]
    assert oe["n"] == 3
    for ans in oe["answers"]:
        assert "user_id" not in ans
    kw_map = {k["keyword"]: k["count"] for k in oe["keyword_frequency"]}
    assert "the" not in kw_map
    assert "avec" not in kw_map
    assert kw_map["remote"] == 2
    assert kw_map["flexible"] == 2
    assert kw_map["collaboration"] == 2

    # Participation over time populated
    assert len(data["participation_over_time"]) >= 1


def test_blind_and_private_permissions_on_results(client):
    """Blind surveys hide results until closed (except creator); private surveys are creator-only."""
    creator = _register(client, "perm_c@example.com", "Creator")
    other = _register(client, "perm_o@example.com", "Other")

    blind_id, *_ = _create_full_survey(client, creator, is_blind=True)
    # Creator can read blind published results; other user & anonymous get 403
    assert client.get(f"/api/surveys/{blind_id}/results", headers=creator).status_code == 200
    r_other = client.get(f"/api/surveys/{blind_id}/results", headers=other)
    assert r_other.status_code == 403
    assert r_other.get_json()["error"]["code"] == "BLIND_RESULTS_HIDDEN"
    assert client.get(f"/api/surveys/{blind_id}/results").status_code == 403

    # Once closed, everyone can read blind survey results
    assert client.post(f"/api/surveys/{blind_id}/close", headers=creator).status_code == 200
    assert client.get(f"/api/surveys/{blind_id}/results", headers=other).status_code == 200
    assert client.get(f"/api/surveys/{blind_id}/results").status_code == 200

    # Private survey remains creator-only even when closed
    priv_id, *_ = _create_full_survey(client, creator, visibility="private")
    assert client.post(f"/api/surveys/{priv_id}/close", headers=creator).status_code == 200
    assert client.get(f"/api/surveys/{priv_id}/results", headers=creator).status_code == 200
    assert client.get(f"/api/surveys/{priv_id}/results", headers=other).status_code == 403
    assert client.get(f"/api/surveys/{priv_id}/results").status_code == 403
