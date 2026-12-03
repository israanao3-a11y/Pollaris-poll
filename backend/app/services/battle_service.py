"""Opinion Battle service comparing left vs right sides of a bipolar question."""

import math
import statistics

from backend.app.config import (
    BATTLE_CLOSE_CALL_GAP_PERCENT,
    DEFAULT_PAGE,
    DEFAULT_PER_PAGE,
    MAX_PER_PAGE,
    PERCENTAGE_MULTIPLIER,
    STAT_ROUND_DECIMALS,
)
from backend.app.extensions import db
from backend.app.models.question import Question
from backend.app.models.response import Response
from backend.app.models.vote import Vote
from backend.app.services.analytics_service import get_survey_for_analytics
from backend.app.utils.errors import BadRequestError, NotFoundError
from backend.app.utils.time import ensure_utc


def _summarize_side(label, side_rows, total_voters, page, per_page):
    """Build metrics and newest-first paginated anonymized arguments for one side."""
    voter_count = len(side_rows)
    share = (
        round((voter_count / total_voters) * PERCENTAGE_MULTIPLIER, STAT_ROUND_DECIMALS)
        if total_voters > 0
        else 0.0
    )

    values = [row[0].numeric_value for row in side_rows]
    mean_position = (
        round(sum(values) / voter_count, STAT_ROUND_DECIMALS)
        if voter_count > 0
        else None
    )
    std_dev = (
        round(statistics.pstdev(values), STAT_ROUND_DECIMALS)
        if voter_count > 0
        else None
    )

    # Order arguments newest first (by response.submitted_at desc, then vote.id desc)
    ordered_arg_rows = sorted(
        (
            (vote, resp)
            for vote, resp in side_rows
            if vote.explanation and vote.explanation.strip()
        ),
        key=lambda pair: (
            ensure_utc(pair[1].submitted_at) if pair[1].submitted_at else ensure_utc(None),
            pair[0].id,
        ),
        reverse=True,
    )

    argument_count = len(ordered_arg_rows)
    total_pages = math.ceil(argument_count / per_page) if argument_count > 0 else 0
    offset = (page - 1) * per_page
    paged_rows = ordered_arg_rows[offset : offset + per_page]

    arguments = [
        {
            "explanation": vote.explanation.strip(),
            "numeric_value": round(float(vote.numeric_value), STAT_ROUND_DECIMALS),
            "submitted_at": (
                ensure_utc(resp.submitted_at).isoformat()
                if resp.submitted_at
                else None
            ),
        }
        for vote, resp in paged_rows
    ]

    return {
        "label": label,
        "voter_count": voter_count,
        "share": share,
        "mean_position": mean_position,
        "std_dev": std_dev,
        "argument_count": argument_count,
        "arguments": arguments,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": argument_count,
            "pages": total_pages,
        },
    }


def get_opinion_battle(
    survey_id,
    question_id,
    viewer_user_id=None,
    page=DEFAULT_PAGE,
    per_page=DEFAULT_PER_PAGE,
):
    """Compare Side A (< midpoint) vs Side B (> midpoint) for a bipolar question."""
    survey = get_survey_for_analytics(survey_id, viewer_user_id=viewer_user_id)

    question = db.session.get(Question, question_id)
    if question is None or question.survey_id != survey.id:
        raise NotFoundError("Question not found in this survey.")
    if question.question_type != "bipolar":
        raise BadRequestError("Opinion battle is only available for bipolar questions.")

    page = max(1, page)
    per_page = max(1, min(per_page, MAX_PER_PAGE))

    rows = (
        db.session.query(Vote, Response)
        .join(Response, Vote.response_id == Response.id)
        .filter(
            Response.survey_id == survey.id,
            Vote.question_id == question.id,
        )
        .all()
    )

    midpoint = (question.scale_min + question.scale_max) / 2.0
    valid_rows = [
        (vote, resp)
        for vote, resp in rows
        if vote.numeric_value is not None
        and not isinstance(vote.numeric_value, bool)
        and math.isfinite(vote.numeric_value)
        and question.scale_min <= vote.numeric_value <= question.scale_max
    ]

    side_a_rows = [(v, r) for v, r in valid_rows if v.numeric_value < midpoint]
    center_rows = [(v, r) for v, r in valid_rows if v.numeric_value == midpoint]
    side_b_rows = [(v, r) for v, r in valid_rows if v.numeric_value > midpoint]

    total_voters = len(valid_rows)
    side_a = _summarize_side(question.left_label, side_a_rows, total_voters, page, per_page)
    side_b = _summarize_side(question.right_label, side_b_rows, total_voters, page, per_page)

    gap = round(abs(side_a["share"] - side_b["share"]), STAT_ROUND_DECIMALS)
    if side_a["voter_count"] == 0 and side_b["voter_count"] == 0:
        strongest_side = None
        is_tie = False
        is_close_call = False
    elif side_a["voter_count"] == side_b["voter_count"]:
        strongest_side = "tie"
        is_tie = True
        is_close_call = True
    else:
        strongest_side = (
            "side_a" if side_a["voter_count"] > side_b["voter_count"] else "side_b"
        )
        is_tie = False
        is_close_call = gap < BATTLE_CLOSE_CALL_GAP_PERCENT

    return {
        "survey_id": survey.id,
        "question_id": question.id,
        "question_text": question.text,
        "scale_min": question.scale_min,
        "scale_max": question.scale_max,
        "midpoint": midpoint,
        "total_voters": total_voters,
        "center_voters": len(center_rows),
        "side_a": side_a,
        "side_b": side_b,
        "strongest_represented_side": strongest_side,
        "is_tie": is_tie,
        "is_close_call": is_close_call,
        "share_gap_percentage_points": gap,
        "close_call_threshold": BATTLE_CLOSE_CALL_GAP_PERCENT,
    }
