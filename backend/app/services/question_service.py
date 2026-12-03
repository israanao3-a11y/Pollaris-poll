"""Question creation, validation, update, deletion, and reordering logic."""

from backend.app.config import (
    DEFAULT_SCALE_MAX,
    DEFAULT_SCALE_MIN,
    MIN_CHOICE_OPTIONS,
    YES_NO_OPTION_NO,
    YES_NO_OPTION_YES,
)
from backend.app.extensions import db
from backend.app.models.option import Option
from backend.app.models.question import Question
from backend.app.models.survey import Survey
from backend.app.utils.errors import BadRequestError, ForbiddenError, NotFoundError


def validate_question_configuration(
    question_type,
    left_label,
    right_label,
    scale_min,
    scale_max,
    options,
):
    """Validate type-specific rules for a question and its options."""
    if scale_min >= scale_max:
        raise BadRequestError("scale_min must be strictly less than scale_max.")

    if question_type == "bipolar":
        if not left_label or not right_label:
            raise BadRequestError(
                "Bipolar questions require both left_label and right_label."
            )
        if options:
            raise BadRequestError("Bipolar questions cannot define selectable options.")

    elif question_type in ("multiple_choice", "ranking"):
        if not options or len(options) < MIN_CHOICE_OPTIONS:
            raise BadRequestError(
                f"{question_type} questions require at least {MIN_CHOICE_OPTIONS} options."
            )

    elif question_type == "yes_no":
        if options:
            raise BadRequestError(
                "yes_no questions automatically generate Oui / Non options."
            )

    elif question_type == "open_ended":
        if options:
            raise BadRequestError("open_ended questions cannot define options.")


def _get_owned_survey_or_raise(survey_id, user_id):
    """Load survey and ensure the caller is its creator."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")
    if survey.creator_id != int(user_id):
        raise ForbiddenError("Only the survey creator can modify questions.")
    return survey


def _build_options_for_type(question, question_type, option_texts):
    """Create Option models appropriate for the given question type."""
    if question_type == "yes_no":
        option_texts = [YES_NO_OPTION_YES, YES_NO_OPTION_NO]
    elif question_type not in ("multiple_choice", "ranking"):
        return

    for idx, text in enumerate(option_texts):
        question.options.append(Option(text=text, position=idx))


def add_question(survey_id, user_id, data):
    """Add a validated question (and any options) to a survey owned by user_id."""
    survey = _get_owned_survey_or_raise(survey_id, user_id)
    if survey.status == "closed":
        raise BadRequestError("Cannot add questions to a closed survey.")

    question_type = data["question_type"]
    left_label = data.get("left_label")
    right_label = data.get("right_label")
    scale_min = data.get("scale_min", DEFAULT_SCALE_MIN)
    scale_max = data.get("scale_max", DEFAULT_SCALE_MAX)
    options = data.get("options")

    validate_question_configuration(
        question_type=question_type,
        left_label=left_label,
        right_label=right_label,
        scale_min=scale_min,
        scale_max=scale_max,
        options=options,
    )

    position = data.get("position")
    if position is None:
        position = len(survey.questions)

    question = Question(
        survey_id=survey.id,
        text=data["text"],
        question_type=question_type,
        is_required=data.get("is_required", True),
        left_label=left_label if question_type == "bipolar" else None,
        right_label=right_label if question_type == "bipolar" else None,
        scale_min=scale_min,
        scale_max=scale_max,
        position=position,
    )
    _build_options_for_type(question, question_type, options)

    db.session.add(question)
    db.session.commit()
    return question


def update_question(question_id, user_id, data):
    """Update an existing question while respecting published survey rules."""
    question = db.session.get(Question, question_id)
    if question is None:
        raise NotFoundError("Question not found.")

    survey = question.survey
    if survey.creator_id != int(user_id):
        raise ForbiddenError("Only the survey creator can modify this question.")
    if survey.status == "closed":
        raise BadRequestError("Cannot modify questions of a closed survey.")

    old_type = question.question_type
    new_type = data.get("question_type", old_type)
    if survey.status == "published" and new_type != old_type:
        raise BadRequestError(
            "Cannot change question_type after a survey has been published."
        )

    new_left = data.get("left_label", question.left_label)
    new_right = data.get("right_label", question.right_label)
    new_min = data.get("scale_min", question.scale_min)
    new_max = data.get("scale_max", question.scale_max)

    if "options" in data:
        options_to_validate = data["options"]
    elif new_type in ("multiple_choice", "ranking"):
        options_to_validate = [opt.text for opt in question.options]
    else:
        options_to_validate = None

    validate_question_configuration(
        question_type=new_type,
        left_label=new_left,
        right_label=new_right,
        scale_min=new_min,
        scale_max=new_max,
        options=options_to_validate,
    )

    if "text" in data:
        question.text = data["text"]
    if "is_required" in data:
        question.is_required = data["is_required"]
    if "position" in data:
        question.position = data["position"]

    question.question_type = new_type
    question.left_label = new_left if new_type == "bipolar" else None
    question.right_label = new_right if new_type == "bipolar" else None
    question.scale_min = new_min
    question.scale_max = new_max

    if "options" in data or new_type != old_type:
        question.options.clear()
        db.session.flush()
        _build_options_for_type(question, new_type, options_to_validate)

    db.session.commit()
    return question


def delete_question(question_id, user_id):
    """Delete a question owned by user_id, keeping published surveys valid."""
    question = db.session.get(Question, question_id)
    if question is None:
        raise NotFoundError("Question not found.")

    survey = question.survey
    if survey.creator_id != int(user_id):
        raise ForbiddenError("Only the survey creator can delete this question.")
    if survey.status == "closed":
        raise BadRequestError("Cannot delete questions from a closed survey.")
    if survey.status == "published" and len(survey.questions) <= 1:
        raise BadRequestError(
            "Cannot delete the last question of a published survey."
        )

    db.session.delete(question)
    db.session.commit()


def reorder_questions(survey_id, user_id, question_ids):
    """Reorder all questions in a survey given a full permutation of question IDs."""
    survey = _get_owned_survey_or_raise(survey_id, user_id)
    if survey.status == "closed":
        raise BadRequestError("Cannot reorder questions of a closed survey.")

    existing_questions = {q.id: q for q in survey.questions}
    if len(question_ids) != len(existing_questions) or set(question_ids) != set(
        existing_questions.keys()
    ):
        raise BadRequestError(
            "question_ids must be a complete permutation of the survey's questions."
        )

    for index, q_id in enumerate(question_ids):
        existing_questions[q_id].position = index

    db.session.commit()
    ordered = Question.query.filter_by(survey_id=survey.id).order_by(Question.position).all()
    return ordered
