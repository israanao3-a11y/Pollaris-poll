"""Question management API routes."""

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.app.services.question_service import (
    add_question,
    delete_question,
    reorder_questions,
    update_question,
)
from backend.app.utils.schemas import (
    QuestionCreateSchema,
    QuestionReorderSchema,
    QuestionUpdateSchema,
)
from backend.app.utils.validators import get_json_body


questions_bp = Blueprint("questions", __name__, url_prefix="/api")

_question_create_schema = QuestionCreateSchema()
_question_update_schema = QuestionUpdateSchema()
_question_reorder_schema = QuestionReorderSchema()


@questions_bp.post("/surveys/<int:survey_id>/questions")
@jwt_required()
def create_question(survey_id):
    """Create a question inside a survey owned by the authenticated user."""
    data = _question_create_schema.load(get_json_body())
    question = add_question(
        survey_id=survey_id,
        user_id=get_jwt_identity(),
        data=data,
    )
    return jsonify({"question": question.to_dict()}), 201


@questions_bp.put("/questions/<int:question_id>")
@jwt_required()
def edit_question(question_id):
    """Update an existing question (creator only; type locked once published)."""
    data = _question_update_schema.load(get_json_body())
    question = update_question(
        question_id=question_id,
        user_id=get_jwt_identity(),
        data=data,
    )
    return jsonify({"question": question.to_dict()}), 200


@questions_bp.delete("/questions/<int:question_id>")
@jwt_required()
def remove_question(question_id):
    """Delete a question from a survey owned by the authenticated user."""
    delete_question(question_id=question_id, user_id=get_jwt_identity())
    return jsonify({"message": "Question deleted."}), 200


@questions_bp.put("/surveys/<int:survey_id>/questions/reorder")
@jwt_required()
def reorder_survey_questions(survey_id):
    """Reorder all questions in a survey according to question_ids list."""
    data = _question_reorder_schema.load(get_json_body())
    questions = reorder_questions(
        survey_id=survey_id,
        user_id=get_jwt_identity(),
        question_ids=data["question_ids"],
    )
    return jsonify({"questions": [q.to_dict() for q in questions]}), 200
