"""Response submission and participation status API routes."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.app.services.voting_service import check_participation, submit_response
from backend.app.utils.validators import get_json_body


responses_bp = Blueprint("responses", __name__, url_prefix="/api")


@responses_bp.post("/surveys/<int:survey_id>/responses")
@jwt_required(optional=True)
def post_survey_response(survey_id):
    """Submit answers for a survey (authenticated or anonymous depending on survey)."""
    payload = get_json_body()
    raw_token = request.headers.get("X-Participation-Token")
    result = submit_response(
        survey_id=survey_id,
        payload=payload,
        user_id=get_jwt_identity(),
        raw_participation_token=raw_token,
    )
    return jsonify(result), 201


@responses_bp.get("/surveys/<int:survey_id>/participation-status")
@jwt_required(optional=True)
def get_participation_status(survey_id):
    """Check whether the caller (JWT or X-Participation-Token) has already voted."""
    raw_token = request.headers.get("X-Participation-Token")
    status = check_participation(
        survey_id=survey_id,
        user_id=get_jwt_identity(),
        raw_participation_token=raw_token,
    )
    return jsonify(status), 200
