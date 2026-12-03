"""Tests for idempotent demo data seeding and --reset safety."""

from backend.app.models.survey import Survey
from backend.app.models.user import User
from backend.app.services.consensus_service import get_survey_consensus
from backend.app.services.evolution_service import get_opinion_evolution
from backend.seed import DEMO_USERS, seed_demo_data


def test_seed_idempotent_and_reset_preserves_non_demo(app, client):
    """seed_demo_data is idempotent, and reset=True deletes only is_demo=True records."""
    # Create a real non-demo user & survey first
    reg = client.post(
        "/api/auth/register",
        json={"username": "RealUser", "email": "real@example.com", "password": "Password123"},
    )
    assert reg.status_code == 201
    token = reg.get_json()["access_token"]
    real_survey_id = client.post(
        "/api/surveys",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "Real Production Poll", "is_demo": False},
    ).get_json()["survey"]["id"]

    with app.app_context():
        res1 = seed_demo_data(reset=False)
        assert res1["skipped"] is False
        demo_count = res1["demo_surveys"]
        assert demo_count >= 13

        # Second run is idempotent
        res2 = seed_demo_data(reset=False)
        assert res2["skipped"] is True
        assert Survey.query.filter_by(is_demo=True).count() == demo_count

        # Verify consensus categories & waves
        high_s = Survey.query.filter_by(title="Sondage Bipolaire — Télétravail hybride").first()
        mod_s = Survey.query.filter_by(title="Sondage Bipolaire — Semaine de 4 jours").first()
        pol_s = Survey.query.filter_by(title="Sondage Bipolaire — IA générative en entreprise").first()
        wave1 = Survey.query.filter_by(title="Baromètre Confiance Numérique — Vague 1").first()

        assert high_s.responses and len(high_s.responses) >= 40
        assert mod_s.responses and len(mod_s.responses) >= 40
        assert pol_s.responses and len(pol_s.responses) >= 40

        claire = User.query.filter_by(email=DEMO_USERS[0]["email"]).first()
        assert get_survey_consensus(high_s.id, claire.id)["overall_classification"] == "high"
        assert get_survey_consensus(mod_s.id, claire.id)["overall_classification"] == "moderate"
        pol_c = get_survey_consensus(pol_s.id, claire.id)
        assert pol_c["overall_classification"] == "low"
        assert pol_c["questions"][0]["polarization"]["is_polarized_indicator"] is True

        evo = get_opinion_evolution(wave1.id, claire.id)
        assert evo["wave_count"] == 3
        assert len(evo["participation_evolution"]) == 3

        # Reset must delete ONLY is_demo=True and keep real survey
        res3 = seed_demo_data(reset=True)
        assert res3["skipped"] is False
        assert Survey.query.get(real_survey_id) is not None
        assert Survey.query.filter_by(is_demo=True).count() == demo_count
