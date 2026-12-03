"""Survey CRUD, listing, visibility enforcement, and lifecycle transitions."""

import math
from sqlalchemy import func

from backend.app.config import (
    ACTIVITY_SURVEY_CLOSED,
    ACTIVITY_SURVEY_PUBLISHED,
    DEFAULT_PAGE,
    DEFAULT_PER_PAGE,
    MAX_PER_PAGE,
    VALID_SORT_OPTIONS,
    VALID_SURVEY_STATUSES,
)
from backend.app.extensions import db
from backend.app.models.activity_event import ActivityEvent
from backend.app.models.response import Response
from backend.app.models.survey import Survey
from backend.app.services.question_service import validate_question_configuration
from backend.app.services.voting_service import (
    calculate_response_count,
    calculate_response_counts,
)
from backend.app.utils.errors import BadRequestError, ForbiddenError, NotFoundError
from backend.app.utils.time import ensure_utc, utcnow


def list_public_surveys(
    search=None,
    category=None,
    status=None,
    sort="newest",
    page=DEFAULT_PAGE,
    per_page=DEFAULT_PER_PAGE,
):
    """List public non-draft surveys with filtering, sorting, pagination, and response counts."""
    if sort not in VALID_SORT_OPTIONS:
        raise BadRequestError(f"Invalid sort option '{sort}'. Must be one of {VALID_SORT_OPTIONS}.")
    if status is not None and status not in VALID_SURVEY_STATUSES:
        raise BadRequestError(
            f"Invalid status '{status}'. Must be one of {VALID_SURVEY_STATUSES}."
        )

    page = max(1, page)
    per_page = max(1, min(per_page, MAX_PER_PAGE))

    response_count_expr = func.count(Response.id)
    query = (
        db.session.query(Survey, response_count_expr.label("response_count"))
        .outerjoin(Response, Response.survey_id == Survey.id)
        .filter(Survey.visibility == "public")
    )

    if status is None:
        query = query.filter(Survey.status == "published")
    elif status == "draft":
        # Draft surveys are never exposed in public listings.
        query = query.filter(Survey.status != "draft", Survey.status == status)
    else:
        query = query.filter(Survey.status == status)

    if search:
        query = query.filter(Survey.title.ilike(f"%{search.strip()}%"))
    if category:
        query = query.filter(Survey.category == category.strip())

    query = query.group_by(Survey.id)

    if sort == "popular":
        query = query.order_by(
            response_count_expr.desc(),
            Survey.created_at.desc(),
            Survey.id.desc(),
        )
    else:
        query = query.order_by(Survey.created_at.desc(), Survey.id.desc())

    total = query.count()
    rows = query.offset((page - 1) * per_page).limit(per_page).all()

    surveys = [
        survey.to_dict(include_questions=False, response_count=int(count or 0))
        for survey, count in rows
    ]
    pages = math.ceil(total / per_page) if total > 0 else 0
    return {
        "surveys": surveys,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": pages,
        },
    }


def list_user_surveys(user_id, status=None, page=DEFAULT_PAGE, per_page=DEFAULT_PER_PAGE):
    """List all surveys created by the authenticated user."""
    if status is not None and status not in VALID_SURVEY_STATUSES:
        raise BadRequestError(
            f"Invalid status '{status}'. Must be one of {VALID_SURVEY_STATUSES}."
        )

    page = max(1, page)
    per_page = max(1, min(per_page, MAX_PER_PAGE))

    query = Survey.query.filter_by(creator_id=int(user_id))
    if status is not None:
        query = query.filter_by(status=status)

    query = query.order_by(Survey.created_at.desc(), Survey.id.desc())
    total = query.count()
    items = query.offset((page - 1) * per_page).limit(per_page).all()

    counts = calculate_response_counts([s.id for s in items])
    pages = math.ceil(total / per_page) if total > 0 else 0
    return {
        "surveys": [
            s.to_dict(include_questions=False, response_count=counts.get(s.id, 0))
            for s in items
        ],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": pages,
        },
    }


def create_survey(user_id, data):
    """Create a new draft survey owned by user_id."""
    parent_survey_id = data.get("parent_survey_id")
    if parent_survey_id is not None:
        parent = db.session.get(Survey, parent_survey_id)
        if parent is None:
            raise NotFoundError("Parent survey not found.")
        if parent.creator_id != int(user_id):
            raise ForbiddenError("Parent survey must belong to the current user.")

    survey = Survey(
        creator_id=int(user_id),
        title=data["title"],
        description=data.get("description"),
        category=data.get("category"),
        cover_image_url=data.get("cover_image_url"),
        visibility=data.get("visibility", "public"),
        status="draft",
        is_anonymous=data.get("is_anonymous", False),
        is_blind=data.get("is_blind", False),
        one_response_per_user=data.get("one_response_per_user", True),
        start_date=data.get("start_date"),
        end_date=data.get("end_date"),
        parent_survey_id=parent_survey_id,
        wave_label=data.get("wave_label"),
        is_demo=data.get("is_demo", False),
    )
    db.session.add(survey)
    db.session.commit()
    return survey


def get_survey_for_viewer(survey_id, viewer_user_id=None):
    """Fetch a survey if the viewer is permitted to see it."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")

    is_creator = viewer_user_id is not None and survey.creator_id == int(viewer_user_id)
    if (survey.visibility == "private" or survey.status == "draft") and not is_creator:
        raise ForbiddenError("You do not have permission to view this survey.")

    return survey, calculate_response_count(survey.id)


def update_survey(survey_id, user_id, data):
    """Update survey fields if the caller is the creator."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")
    if survey.creator_id != int(user_id):
        raise ForbiddenError("Only the survey creator can update this survey.")

    new_start = ensure_utc(data["start_date"]) if "start_date" in data else ensure_utc(survey.start_date)
    new_end = ensure_utc(data["end_date"]) if "end_date" in data else ensure_utc(survey.end_date)
    if new_start is not None and new_end is not None and new_end <= new_start:
        raise BadRequestError("end_date must be strictly after start_date.")

    if "parent_survey_id" in data and data["parent_survey_id"] is not None:
        if data["parent_survey_id"] == survey.id:
            raise BadRequestError("A survey cannot reference itself as parent_survey_id.")
        parent = db.session.get(Survey, data["parent_survey_id"])
        if parent is None:
            raise NotFoundError("Parent survey not found.")
        if parent.creator_id != int(user_id):
            raise ForbiddenError("Parent survey must belong to the current user.")

    updatable_fields = (
        "title",
        "description",
        "category",
        "cover_image_url",
        "visibility",
        "is_anonymous",
        "is_blind",
        "one_response_per_user",
        "start_date",
        "end_date",
        "parent_survey_id",
        "wave_label",
        "is_demo",
    )
    for field in updatable_fields:
        if field in data:
            setattr(survey, field, data[field])

    db.session.commit()
    return survey, calculate_response_count(survey.id)


def delete_survey(survey_id, user_id):
    """Delete a survey owned by user_id."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")
    if survey.creator_id != int(user_id):
        raise ForbiddenError("Only the survey creator can delete this survey.")

    db.session.delete(survey)
    db.session.commit()


def publish_survey(survey_id, user_id):
    """Transition a draft survey to published after verifying it has valid questions."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")
    if survey.creator_id != int(user_id):
        raise ForbiddenError("Only the survey creator can publish this survey.")
    if survey.status == "closed":
        raise BadRequestError("Cannot publish a closed survey.")
    if survey.status == "published":
        raise BadRequestError("Survey is already published.")
    if not survey.questions:
        raise BadRequestError("Survey must have at least one valid question to be published.")

    for question in survey.questions:
        option_texts = [opt.text for opt in question.options]
        if question.question_type == "yes_no":
            if len(option_texts) != 2:
                raise BadRequestError("yes_no questions must have two options (Oui / Non).")
            options_arg = None
        else:
            options_arg = option_texts or None
        validate_question_configuration(
            question_type=question.question_type,
            left_label=question.left_label,
            right_label=question.right_label,
            scale_min=question.scale_min,
            scale_max=question.scale_max,
            options=options_arg,
        )

    survey.status = "published"
    survey.published_at = utcnow()
    db.session.add(
        ActivityEvent(
            user_id=survey.creator_id,
            type=ACTIVITY_SURVEY_PUBLISHED,
            survey_id=survey.id,
        )
    )
    db.session.commit()
    return survey, calculate_response_count(survey.id)


def close_survey(survey_id, user_id):
    """Transition a published survey to closed."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")
    if survey.creator_id != int(user_id):
        raise ForbiddenError("Only the survey creator can close this survey.")
    if survey.status == "closed":
        raise BadRequestError("Survey is already closed.")
    if survey.status != "published":
        raise BadRequestError("Only published surveys can be closed.")

    survey.status = "closed"
    db.session.add(
        ActivityEvent(
            user_id=survey.creator_id,
            type=ACTIVITY_SURVEY_CLOSED,
            survey_id=survey.id,
        )
    )
    db.session.commit()
    return survey, calculate_response_count(survey.id)
