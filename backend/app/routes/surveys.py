"""Survey API routes."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.app.config import DEFAULT_PAGE, DEFAULT_PER_PAGE
from backend.app.services.survey_service import (
    close_survey,
    create_survey,
    delete_survey,
    get_survey_for_viewer,
    list_public_surveys,
    list_user_surveys,
    publish_survey,
    update_survey,
)
from backend.app.utils.errors import BadRequestError
from backend.app.utils.schemas import SurveyCreateSchema, SurveyUpdateSchema
from backend.app.utils.validators import get_json_body


surveys_bp = Blueprint("surveys", __name__, url_prefix="/api")

_survey_create_schema = SurveyCreateSchema()
_survey_update_schema = SurveyUpdateSchema()


def _parse_int_arg(name, default):
    """Parse an integer query parameter or raise BadRequestError."""
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise BadRequestError(f"Query parameter '{name}' must be an integer.") from exc


@surveys_bp.get("/surveys")
def get_public_surveys():
    """List public surveys with optional search, category/status filters, sorting, and pagination."""
    search = request.args.get("search") or request.args.get("q")
    category = request.args.get("category")
    status = request.args.get("status")
    sort = request.args.get("sort", "newest")
    page = _parse_int_arg("page", DEFAULT_PAGE)
    per_page = _parse_int_arg("per_page", DEFAULT_PER_PAGE)

    result = list_public_surveys(
        search=search,
        category=category,
        status=status,
        sort=sort,
        page=page,
        per_page=per_page,
    )
    return jsonify(result), 200


@surveys_bp.post("/surveys")
@jwt_required()
def create_new_survey():
    """Create a new draft survey for the authenticated user."""
    data = _survey_create_schema.load(get_json_body())
    survey = create_survey(user_id=get_jwt_identity(), data=data)
    return jsonify({"survey": survey.to_dict(include_questions=True, response_count=0)}), 201


@surveys_bp.get("/surveys/<int:survey_id>")
@jwt_required(optional=True)
def get_survey_detail(survey_id):
    """Fetch full survey metadata and questions if visible to the caller."""
    viewer_id = get_jwt_identity()
    survey, response_count = get_survey_for_viewer(survey_id, viewer_user_id=viewer_id)
    return (
        jsonify(
            {"survey": survey.to_dict(include_questions=True, response_count=response_count)}
        ),
        200,
    )


@surveys_bp.put("/surveys/<int:survey_id>")
@jwt_required()
def update_existing_survey(survey_id):
    """Update a survey owned by the authenticated user."""
    data = _survey_update_schema.load(get_json_body())
    survey, response_count = update_survey(
        survey_id=survey_id,
        user_id=get_jwt_identity(),
        data=data,
    )
    return (
        jsonify(
            {"survey": survey.to_dict(include_questions=True, response_count=response_count)}
        ),
        200,
    )


@surveys_bp.delete("/surveys/<int:survey_id>")
@jwt_required()
def remove_survey(survey_id):
    """Delete a survey owned by the authenticated user."""
    delete_survey(survey_id=survey_id, user_id=get_jwt_identity())
    return jsonify({"message": "Survey deleted."}), 200


@surveys_bp.post("/surveys/<int:survey_id>/publish")
@jwt_required()
def publish_existing_survey(survey_id):
    """Publish a draft survey after validating its questions."""
    survey, response_count = publish_survey(
        survey_id=survey_id,
        user_id=get_jwt_identity(),
    )
    return (
        jsonify(
            {"survey": survey.to_dict(include_questions=True, response_count=response_count)}
        ),
        200,
    )


@surveys_bp.post("/surveys/<int:survey_id>/close")
@jwt_required()
def close_existing_survey(survey_id):
    """Close a published survey."""
    survey, response_count = close_survey(
        survey_id=survey_id,
        user_id=get_jwt_identity(),
    )
    return (
        jsonify(
            {"survey": survey.to_dict(include_questions=True, response_count=response_count)}
        ),
        200,
    )


@surveys_bp.get("/users/me/surveys")
@jwt_required()
def get_my_surveys():
    """Return surveys created by the currently authenticated user."""
    status = request.args.get("status")
    page = _parse_int_arg("page", DEFAULT_PAGE)
    per_page = _parse_int_arg("per_page", DEFAULT_PER_PAGE)
    result = list_user_surveys(
        user_id=get_jwt_identity(),
        status=status,
        page=page,
        per_page=per_page,
    )
    return jsonify(result), 200
