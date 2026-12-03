"""Tests for Phase 5 Decision Passport JSON and PDF generation."""


def _register(client, email, username="user"):
    r = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.get_json()['access_token']}"}


def test_decision_passport_json_pdf_and_permissions(client):
    """Decision passport returns structured JSON, non-empty PDF, and respects blind/private."""
    creator = _register(client, "pass_c@example.com", "Creator")
    other = _register(client, "pass_o@example.com", "Other")

    sid = client.post(
        "/api/surveys",
        headers=creator,
        json={
            "title": "Decision Passport Poll",
            "description": "Evaluating office policy",
            "category": "HR",
            "is_anonymous": True,
            "is_blind": True,
        },
    ).get_json()["survey"]["id"]

    q_bip = client.post(
        f"/api/surveys/{sid}/questions",
        headers=creator,
        json={
            "text": "Remote vs Office",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
        },
    ).get_json()["question"]["id"]

    q_yn = client.post(
        f"/api/surveys/{sid}/questions",
        headers=creator,
        json={"text": "Approve pilot?", "question_type": "yes_no"},
    ).get_json()["question"]

    assert client.post(f"/api/surveys/{sid}/publish", headers=creator).status_code == 200

    for val, opt_idx in [(20, 0), (80, 1), (25, 0)]:
        assert (
            client.post(
                f"/api/surveys/{sid}/responses",
                json={
                    "answers": [
                        {"question_id": q_bip, "numeric_value": val},
                        {"question_id": q_yn["id"], "option_id": q_yn["options"][opt_idx]["id"]},
                    ]
                },
            ).status_code
            == 201
        )

    # Blind published survey blocks other users on both JSON and PDF
    assert (
        client.get(f"/api/surveys/{sid}/decision-passport", headers=other).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/surveys/{sid}/decision-passport?format=pdf", headers=other
        ).status_code
        == 403
    )

    # Invalid format returns 400
    assert (
        client.get(
            f"/api/surveys/{sid}/decision-passport?format=docx", headers=creator
        ).status_code
        == 400
    )

    # Creator JSON passport
    json_resp = client.get(f"/api/surveys/{sid}/decision-passport", headers=creator)
    assert json_resp.status_code == 200
    passport = json_resp.get_json()
    assert passport["title"] == "Decision Passport Poll"
    assert passport["participants"] == 3
    assert passport["number_of_questions"] == 2
    assert len(passport["statistical_observations"]) >= 3
    assert passport["generated_at"]
    assert passport["questions"][0]["consensus"]["score"] is not None
    assert passport["questions"][0]["opinion_comparison"]["strongest_represented_side"] == "side_a"

    # Creator PDF passport
    pdf_resp = client.get(
        f"/api/surveys/{sid}/decision-passport?format=pdf", headers=creator
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.content_type == "application/pdf"
    assert len(pdf_resp.data) > 1000
    assert pdf_resp.data.startswith(b"%PDF-")

    # After closing blind survey, anonymous caller can download PDF
    assert client.post(f"/api/surveys/{sid}/close", headers=creator).status_code == 200
    public_pdf = client.get(f"/api/surveys/{sid}/decision-passport?format=pdf")
    assert public_pdf.status_code == 200
    assert public_pdf.content_type == "application/pdf"
