"""Analytics API routes (results, consensus, battle, evolution, passport, stats)."""

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.app.config import (
    ACTIVITY_PASSPORT_GENERATED,
    DEFAULT_PAGE,
    DEFAULT_PER_PAGE,
    VALID_PASSPORT_FORMATS,
)
from backend.app.extensions import db
from backend.app.models.activity_event import ActivityEvent
from backend.app.services.analytics_service import get_survey_results
from backend.app.services.battle_service import get_opinion_battle
from backend.app.services.consensus_service import get_survey_consensus
from backend.app.services.evolution_service import (
    create_survey_wave,
    get_opinion_evolution,
)
from backend.app.services.passport_service import (
    build_decision_passport,
    render_decision_passport_pdf,
)
from backend.app.services.stats_service import (
    get_creator_overview_stats,
    get_public_platform_stats,
)
from backend.app.utils.errors import BadRequestError
from backend.app.utils.schemas import WaveCreateSchema
from backend.app.utils.validators import get_json_body


analytics_bp = Blueprint("analytics", __name__, url_prefix="/api")

_wave_create_schema = WaveCreateSchema()


@analytics_bp.get("/surveys/<int:survey_id>/results")
@jwt_required(optional=True)
def survey_results(survey_id):
    """Return chart-ready aggregated results for a survey."""
    data = get_survey_results(survey_id, viewer_user_id=get_jwt_identity())
    return jsonify(data), 200


@analytics_bp.get("/surveys/<int:survey_id>/consensus")
@jwt_required(optional=True)
def survey_consensus(survey_id):
    """Return consensus scores and polarization indicators for bipolar questions."""
    data = get_survey_consensus(survey_id, viewer_user_id=get_jwt_identity())
    return jsonify(data), 200


def _parse_int_query(name, default=None, required=False):
    """Parse an integer query parameter or raise BadRequestError."""
    raw = request.args.get(name)
    if raw is None:
        if required:
            raise BadRequestError(f"Query parameter '{name}' is required.")
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise BadRequestError(f"Query parameter '{name}' must be an integer.") from exc


@analytics_bp.get("/surveys/<int:survey_id>/battle")
@jwt_required(optional=True)
def survey_battle(survey_id):
    """Return Opinion Battle comparison for a single bipolar question."""
    question_id = _parse_int_query("question_id", required=True)
    page = _parse_int_query("page", default=DEFAULT_PAGE)
    per_page = _parse_int_query("per_page", default=DEFAULT_PER_PAGE)
    data = get_opinion_battle(
        survey_id=survey_id,
        question_id=question_id,
        viewer_user_id=get_jwt_identity(),
        page=page,
        per_page=per_page,
    )
    return jsonify(data), 200


@analytics_bp.post("/surveys/<int:survey_id>/waves")
@jwt_required()
def create_wave(survey_id):
    """Create a new dated draft wave cloning the survey's questions."""
    payload = _wave_create_schema.load(get_json_body())
    wave = create_survey_wave(
        survey_id=survey_id,
        user_id=get_jwt_identity(),
        data=payload,
    )
    return jsonify({"survey": wave.to_dict(include_questions=True, response_count=0)}), 201


@analytics_bp.get("/surveys/<int:survey_id>/evolution")
@jwt_required(optional=True)
def survey_evolution(survey_id):
    """Return longitudinal opinion and participation evolution across survey waves."""
    data = get_opinion_evolution(survey_id, viewer_user_id=get_jwt_identity())
    return jsonify(data), 200


@analytics_bp.get("/surveys/<int:survey_id>/decision-passport")
@jwt_required(optional=True)
def survey_decision_passport(survey_id):
    """Return the Decision Passport as JSON or PDF (?format=pdf)."""
    fmt = (request.args.get("format") or "json").lower()
    if fmt not in VALID_PASSPORT_FORMATS:
        raise BadRequestError(
            f"Invalid format '{fmt}'. Must be one of {VALID_PASSPORT_FORMATS}."
        )

    passport = build_decision_passport(survey_id, viewer_user_id=get_jwt_identity())
    db.session.add(
        ActivityEvent(
            user_id=passport["creator_id"],
            type=ACTIVITY_PASSPORT_GENERATED,
            survey_id=survey_id,
        )
    )
    db.session.commit()
    if fmt == "pdf":
        pdf_buffer = render_decision_passport_pdf(passport)
        return send_file(
            pdf_buffer,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"polaris-decision-passport-{survey_id}.pdf",
        )
    return jsonify(passport), 200


@analytics_bp.get("/stats/overview")
@jwt_required()
def stats_overview():
    """Return overview analytics for the authenticated survey creator."""
    data = get_creator_overview_stats(get_jwt_identity())
    return jsonify(data), 200


@analytics_bp.get("/stats/public")
def stats_public():
    """Return real landing-page platform counts with demo data separated."""
    return jsonify(get_public_platform_stats()), 200
