"""Tests for Phase 2 consensus scoring and polarization indicator."""

from backend.app.config import MIN_RESPONSES_FOR_POLARIZATION
from backend.app.services.consensus_service import (
    compute_consensus_score,
    compute_polarization_indicator,
)


def _register(client, email, username="user"):
    r = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "Password123"},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.get_json()['access_token']}"}


def _create_bipolar_survey(client, headers, is_blind=False):
    sid = client.post(
        "/api/surveys",
        headers=headers,
        json={"title": "Consensus Poll", "is_anonymous": True, "is_blind": is_blind},
    ).get_json()["survey"]["id"]
    qid = client.post(
        f"/api/surveys/{sid}/questions",
        headers=headers,
        json={
            "text": "Remote vs Office",
            "question_type": "bipolar",
            "left_label": "Remote",
            "right_label": "Office",
        },
    ).get_json()["question"]["id"]
    assert client.post(f"/api/surveys/{sid}/publish", headers=headers).status_code == 200
    return sid, qid


def test_consensus_unit_exact_values():
    """Unit tests: all 50 -> 100; half 0/half 100 -> 0; uniform -> ~42; single -> 100."""
    # All 50 on [0, 100] -> normalized 0.5 -> score 100
    score_same, std_same = compute_consensus_score([0.5] * 10)
    assert score_same == 100.0
    assert std_same == 0.0

    # Half 0, half 100 -> normalized [0]*10 + [1]*10 -> score 0
    score_split, std_split = compute_consensus_score([0.0] * 10 + [1.0] * 10)
    assert score_split == 0.0
    assert std_split == 0.5

    # Uniform spread across 0..100 -> score ~42
    uniform_norm = [v / 100.0 for v in range(0, 101)]
    score_uniform, _ = compute_consensus_score(uniform_norm)
    assert 41.0 <= score_uniform <= 43.0

    # Single response -> score 100 (trivial zero spread)
    score_single, std_single = compute_consensus_score([0.2])
    assert score_single == 100.0
    assert std_single == 0.0


def test_polarization_indicator_threshold_and_non_polarized_uniform():
    """Polarization requires n >= 30; uniform low consensus is not labeled polarized."""
    # n < 30 -> insufficient_data
    small = compute_polarization_indicator(
        values=[0.0] * 10 + [100.0] * 10,
        scale_min=0,
        scale_max=100,
        distribution={"left_count": 10, "center_count": 0, "right_count": 10},
    )
    assert small["status"] == "insufficient_data"
    assert small["is_polarized_indicator"] is False

    # n == 30 bimodal split (15 at 0, 15 at 100) -> polarized_indication
    bimodal = compute_polarization_indicator(
        values=[0.0] * 15 + [100.0] * 15,
        scale_min=0,
        scale_max=100,
        distribution={"left_count": 15, "center_count": 0, "right_count": 15},
    )
    assert bimodal["status"] == "polarized_indication"
    assert bimodal["is_polarized_indicator"] is True

    # n == 30 uniform spread -> low consensus, NOT polarized
    uniform_vals = [float(i * 100 / 29) for i in range(MIN_RESPONSES_FOR_POLARIZATION)]
    uniform_pol = compute_polarization_indicator(
        values=uniform_vals,
        scale_min=0,
        scale_max=100,
        distribution={"left_count": 15, "center_count": 0, "right_count": 15},
    )
    assert uniform_pol["status"] == "not_polarized"
    assert uniform_pol["is_polarized_indicator"] is False


def test_consensus_endpoint_single_split_and_blind_permissions(client):
    """GET /api/surveys/<id>/consensus computes scores, classification, and respects blind."""
    creator = _register(client, "cons_c@example.com", "Creator")
    other = _register(client, "cons_o@example.com", "Other")
    sid, qid = _create_bipolar_survey(client, creator, is_blind=True)

    # Single response -> score 100, single response note, blind blocks other user
    assert (
        client.post(
            f"/api/surveys/{sid}/responses",
            json={"answers": [{"question_id": qid, "numeric_value": 50}]},
        ).status_code
        == 201
    )
    assert client.get(f"/api/surveys/{sid}/consensus", headers=other).status_code == 403

    r_single = client.get(f"/api/surveys/{sid}/consensus", headers=creator)
    assert r_single.status_code == 200
    q_report = r_single.get_json()["questions"][0]
    assert q_report["score"] == 100.0
    assert q_report["classification"] == "high"
    assert "Only 1 response" in q_report["interpretation"]

    # Add extreme opposite votes (0 and 100) to drive consensus low, while n < 30
    for val in [0, 100, 0, 100, 0]:
        client.post(
            f"/api/surveys/{sid}/responses",
            json={"answers": [{"question_id": qid, "numeric_value": val}]},
        )

    assert client.post(f"/api/surveys/{sid}/close", headers=creator).status_code == 200
    r_closed = client.get(f"/api/surveys/{sid}/consensus", headers=other)
    assert r_closed.status_code == 200
    body = r_closed.get_json()
    q_low = body["questions"][0]
    assert q_low["classification"] == "low"
    assert q_low["polarization"]["status"] == "insufficient_data"
    assert "opposing" not in q_low["interpretation"].lower()
