"""Voting engine service: validation, submission, participation tracking, and counts."""

import hashlib
import math
import secrets
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from backend.app.config import (
    ACTIVITY_RESPONSE_RECEIVED,
    MAX_BIPOLAR_EXPLANATION_LENGTH,
    MAX_OPEN_ENDED_LENGTH,
    MIN_OPEN_ENDED_LENGTH,
    PARTICIPATION_TOKEN_BYTES,
)
from backend.app.extensions import db
from backend.app.models.activity_event import ActivityEvent
from backend.app.models.response import Response
from backend.app.models.survey import Survey
from backend.app.models.vote import Vote
from backend.app.utils.errors import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from backend.app.utils.time import ensure_utc, utcnow


def hash_participation_token(raw_token):
    """Return the SHA-256 hex digest of an anonymous participation token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def calculate_response_count(survey_id):
    """Return the total number of submitted responses for a single survey."""
    count = (
        db.session.query(func.count(Response.id))
        .filter(Response.survey_id == survey_id)
        .scalar()
    )
    return int(count or 0)


def calculate_response_counts(survey_ids):
    """Return a dict mapping each survey_id in survey_ids to its response count."""
    if not survey_ids:
        return {}
    rows = (
        db.session.query(Response.survey_id, func.count(Response.id))
        .filter(Response.survey_id.in_(survey_ids))
        .group_by(Response.survey_id)
        .all()
    )
    counts = {survey_id: int(total) for survey_id, total in rows}
    return {survey_id: counts.get(survey_id, 0) for survey_id in survey_ids}


def _assert_survey_accepts_votes(survey, user_id):
    """Verify survey visibility, lifecycle status, and active time window."""
    is_creator = user_id is not None and survey.creator_id == int(user_id)
    if survey.visibility == "private" and not is_creator:
        raise ForbiddenError("You do not have permission to vote on this private survey.")

    if survey.status == "draft":
        raise BadRequestError(
            "This survey is still a draft and is not accepting responses.",
            code="SURVEY_NOT_PUBLISHED",
        )
    if survey.status == "closed":
        raise BadRequestError(
            "This survey is closed and is no longer accepting responses.",
            code="SURVEY_CLOSED",
        )

    now = utcnow()
    start_date = ensure_utc(survey.start_date)
    end_date = ensure_utc(survey.end_date)
    if start_date is not None and now < start_date:
        raise BadRequestError(
            "This survey has not started yet.",
            code="SURVEY_NOT_STARTED",
        )
    if end_date is not None and now > end_date:
        raise BadRequestError(
            "This survey has expired.",
            code="SURVEY_EXPIRED",
        )


def _reject_disallowed_fields(answer, allowed_fields, question_type):
    """Reject any non-null field on an answer that does not belong to its question type."""
    known_answer_fields = {
        "question_id",
        "numeric_value",
        "text_value",
        "explanation",
        "option_id",
        "option_ids",
        "rankings",
    }
    unexpected = set(answer.keys()) - known_answer_fields
    if unexpected:
        raise BadRequestError(
            f"Unknown answer field(s) {sorted(unexpected)} for question {answer.get('question_id')}."
        )
    for field in known_answer_fields - allowed_fields - {"question_id"}:
        if answer.get(field) is not None:
            raise BadRequestError(
                f"Field '{field}' is not allowed for '{question_type}' questions."
            )


def _validate_bipolar_answer(question, answer):
    """Validate and build Vote instance for a bipolar spectrum question."""
    _reject_disallowed_fields(answer, {"numeric_value", "explanation"}, "bipolar")

    value = answer.get("numeric_value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BadRequestError(
            f"Question {question.id} requires a numeric_value."
        )
    if not math.isfinite(value):
        raise BadRequestError(
            f"Question {question.id} numeric_value must be a finite number."
        )
    if value < question.scale_min or value > question.scale_max:
        raise BadRequestError(
            f"Question {question.id} numeric_value must be between "
            f"{question.scale_min} and {question.scale_max}."
        )

    explanation = answer.get("explanation")
    if explanation is not None:
        if not isinstance(explanation, str):
            raise BadRequestError(
                f"Question {question.id} explanation must be a string."
            )
        explanation = explanation.strip() or None
        if explanation is not None and len(explanation) > MAX_BIPOLAR_EXPLANATION_LENGTH:
            raise BadRequestError(
                f"Question {question.id} explanation exceeds {MAX_BIPOLAR_EXPLANATION_LENGTH} characters."
            )

    return [
        Vote(
            question_id=question.id,
            numeric_value=float(value),
            explanation=explanation,
        )
    ]


def _validate_multiple_choice_answer(question, answer):
    """Validate and build Vote instances for a multiple_choice question."""
    _reject_disallowed_fields(answer, {"option_id", "option_ids"}, "multiple_choice")

    has_single = answer.get("option_id") is not None
    has_multi = answer.get("option_ids") is not None
    if has_single and has_multi:
        raise BadRequestError(
            f"Provide either option_id or option_ids (not both) for question {question.id}."
        )

    if has_single:
        option_ids = [answer["option_id"]]
    elif has_multi:
        option_ids = answer["option_ids"]
    else:
        raise BadRequestError(
            f"Question {question.id} requires at least one selected option."
        )

    if not isinstance(option_ids, list) or len(option_ids) == 0:
        raise BadRequestError(
            f"Question {question.id} requires a non-empty list of option_ids."
        )

    valid_option_ids = {opt.id for opt in question.options}
    seen = set()
    votes = []
    for oid in option_ids:
        if isinstance(oid, bool) or not isinstance(oid, int):
            raise BadRequestError(f"Invalid option_id '{oid}' for question {question.id}.")
        if oid not in valid_option_ids:
            raise BadRequestError(
                f"Option {oid} does not belong to question {question.id}."
            )
        if oid in seen:
            raise BadRequestError(
                f"Duplicate option_id {oid} for question {question.id}."
            )
        seen.add(oid)
        votes.append(Vote(question_id=question.id, option_id=oid))
    return votes


def _validate_yes_no_answer(question, answer):
    """Validate and build a Vote instance for a yes_no question."""
    _reject_disallowed_fields(answer, {"option_id"}, "yes_no")

    option_id = answer.get("option_id")
    if isinstance(option_id, bool) or not isinstance(option_id, int):
        raise BadRequestError(f"Question {question.id} requires an integer option_id.")

    valid_option_ids = {opt.id for opt in question.options}
    if option_id not in valid_option_ids:
        raise BadRequestError(
            f"Option {option_id} does not belong to question {question.id}."
        )

    return [Vote(question_id=question.id, option_id=option_id)]


def _validate_ranking_answer(question, answer):
    """Validate full permutation ranking and build Vote rows for ranks 1..N."""
    _reject_disallowed_fields(answer, {"rankings", "option_ids"}, "ranking")

    expected_option_ids = {opt.id for opt in question.options}
    option_count = len(expected_option_ids)
    expected_ranks = set(range(1, option_count + 1))

    has_rankings = answer.get("rankings") is not None
    has_ordered_ids = answer.get("option_ids") is not None
    if has_rankings and has_ordered_ids:
        raise BadRequestError(
            f"Provide either rankings or option_ids (not both) for question {question.id}."
        )
    if not has_rankings and not has_ordered_ids:
        raise BadRequestError(
            f"Question {question.id} requires a full ranking permutation of all options."
        )

    pairs = []
    if has_ordered_ids:
        ordered_ids = answer["option_ids"]
        if not isinstance(ordered_ids, list):
            raise BadRequestError(f"option_ids must be a list for question {question.id}.")
        for idx, oid in enumerate(ordered_ids, start=1):
            pairs.append((oid, idx))
    else:
        raw_rankings = answer["rankings"]
        if not isinstance(raw_rankings, list):
            raise BadRequestError(f"rankings must be a list for question {question.id}.")
        for item in raw_rankings:
            if not isinstance(item, dict):
                raise BadRequestError(
                    f"Each ranking entry for question {question.id} must be an object."
                )
            oid = item.get("option_id")
            rank = item.get("rank", item.get("numeric_value"))
            pairs.append((oid, rank))

    if len(pairs) != option_count:
        raise BadRequestError(
            f"Ranking for question {question.id} must include all {option_count} options."
        )

    seen_options = set()
    seen_ranks = set()
    votes = []
    for oid, rank in pairs:
        if isinstance(oid, bool) or not isinstance(oid, int):
            raise BadRequestError(f"Invalid option_id '{oid}' in ranking for question {question.id}.")
        if oid not in expected_option_ids:
            raise BadRequestError(
                f"Option {oid} does not belong to question {question.id}."
            )
        if oid in seen_options:
            raise BadRequestError(
                f"Duplicate option_id {oid} in ranking for question {question.id}."
            )
        if isinstance(rank, bool) or not isinstance(rank, int):
            raise BadRequestError(
                f"Rank must be an integer between 1 and {option_count} for question {question.id}."
            )
        if rank not in expected_ranks:
            raise BadRequestError(
                f"Rank {rank} is out of range 1..{option_count} for question {question.id}."
            )
        if rank in seen_ranks:
            raise BadRequestError(
                f"Duplicate rank {rank} in ranking for question {question.id}."
            )
        seen_options.add(oid)
        seen_ranks.add(rank)
        votes.append(
            Vote(question_id=question.id, option_id=oid, numeric_value=float(rank))
        )

    return votes


def _validate_open_ended_answer(question, answer):
    """Validate and build a Vote instance for an open_ended question."""
    _reject_disallowed_fields(answer, {"text_value"}, "open_ended")

    text_value = answer.get("text_value")
    if not isinstance(text_value, str):
        raise BadRequestError(f"Question {question.id} requires a text_value string.")
    stripped = text_value.strip()
    if len(stripped) < MIN_OPEN_ENDED_LENGTH or len(stripped) > MAX_OPEN_ENDED_LENGTH:
        raise BadRequestError(
            f"Question {question.id} text_value must be between "
            f"{MIN_OPEN_ENDED_LENGTH} and {MAX_OPEN_ENDED_LENGTH} characters."
        )

    return [Vote(question_id=question.id, text_value=stripped)]


_VALIDATORS_BY_TYPE = {
    "bipolar": _validate_bipolar_answer,
    "multiple_choice": _validate_multiple_choice_answer,
    "yes_no": _validate_yes_no_answer,
    "ranking": _validate_ranking_answer,
    "open_ended": _validate_open_ended_answer,
}


def validate_response(survey, payload):
    """Validate all answers against the survey's questions and return Vote objects."""
    if not isinstance(payload, dict) or not isinstance(payload.get("answers"), list):
        raise BadRequestError("Request body must include an 'answers' list.")

    questions_by_id = {q.id: q for q in survey.questions}
    answered_question_ids = set()
    votes = []

    for answer in payload["answers"]:
        if not isinstance(answer, dict):
            raise BadRequestError("Each answer must be a JSON object.")

        q_id = answer.get("question_id")
        if isinstance(q_id, bool) or not isinstance(q_id, int):
            raise BadRequestError("Each answer must include an integer 'question_id'.")
        if q_id not in questions_by_id:
            raise BadRequestError(
                f"Question {q_id} does not belong to survey {survey.id}."
            )
        if q_id in answered_question_ids:
            raise BadRequestError(
                f"Duplicate answer provided for question {q_id}."
            )

        answered_question_ids.add(q_id)
        question = questions_by_id[q_id]
        validator = _VALIDATORS_BY_TYPE[question.question_type]
        votes.extend(validator(question, answer))

    for question in survey.questions:
        if question.is_required and question.id not in answered_question_ids:
            raise BadRequestError(
                f"Missing required answer for question {question.id}."
            )

    return votes


def check_participation(survey_id, user_id=None, raw_participation_token=None):
    """Check whether the user or anonymous token has already responded to survey_id."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")

    is_creator = user_id is not None and survey.creator_id == int(user_id)
    if (survey.visibility == "private" or survey.status == "draft") and not is_creator:
        raise ForbiddenError("You do not have permission to view this survey.")

    if survey.is_anonymous:
        if not raw_participation_token:
            has_participated = False
        else:
            token_hash = hash_participation_token(raw_participation_token)
            has_participated = (
                db.session.query(Response.id)
                .filter_by(survey_id=survey.id, participation_token_hash=token_hash)
                .first()
                is not None
            )
    else:
        if user_id is None:
            has_participated = False
        else:
            has_participated = (
                db.session.query(Response.id)
                .filter_by(survey_id=survey.id, user_id=int(user_id))
                .first()
                is not None
            )

    return {
        "survey_id": survey.id,
        "has_participated": has_participated,
        "is_anonymous": survey.is_anonymous,
    }


def submit_response(survey_id, payload, user_id=None, raw_participation_token=None):
    """Validate and persist a full survey response transactionally."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")

    _assert_survey_accepts_votes(survey, user_id)

    issued_raw_token = None
    stored_user_id = None
    stored_token_hash = None

    if survey.is_anonymous:
        if raw_participation_token:
            candidate_hash = hash_participation_token(raw_participation_token)
            already_voted = (
                db.session.query(Response.id)
                .filter_by(
                    survey_id=survey.id,
                    participation_token_hash=candidate_hash,
                )
                .first()
                is not None
            )
            if already_voted:
                raise ConflictError("You have already responded to this survey.")

        issued_raw_token = secrets.token_urlsafe(PARTICIPATION_TOKEN_BYTES)
        stored_token_hash = hash_participation_token(issued_raw_token)
        stored_user_id = None
    else:
        if user_id is None:
            raise UnauthorizedError(
                "Authentication is required to submit a response to this survey."
            )
        stored_user_id = int(user_id)
        already_voted = (
            db.session.query(Response.id)
            .filter_by(survey_id=survey.id, user_id=stored_user_id)
            .first()
            is not None
        )
        if already_voted:
            raise ConflictError("You have already responded to this survey.")

    votes = validate_response(survey, payload)

    response = Response(
        survey_id=survey.id,
        user_id=stored_user_id,
        participation_token_hash=stored_token_hash,
    )
    response.votes.extend(votes)
    db.session.add(response)
    db.session.add(
        ActivityEvent(
            user_id=survey.creator_id,
            type=ACTIVITY_RESPONSE_RECEIVED,
            survey_id=survey.id,
        )
    )

    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ConflictError("You have already responded to this survey.") from exc

    result = {
        "response": response.to_dict(),
        "vote_count": len(votes),
    }
    if issued_raw_token is not None:
        result["participation_token"] = issued_raw_token
    return result
