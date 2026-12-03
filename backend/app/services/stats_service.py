"""Platform-wide public statistics and creator overview dashboard service."""

from datetime import timedelta
from sqlalchemy import func

from backend.app.config import (
    DAYS_IN_WEEK,
    PERCENTAGE_MULTIPLIER,
    STAT_ROUND_DECIMALS,
    STATS_LATEST_RESULTS_LIMIT,
    STATS_RECENT_ACTIVITY_LIMIT,
    STATS_TREND_DAYS,
    WEEKDAY_LABELS_FR,
)
from backend.app.extensions import db
from backend.app.models.activity_event import ActivityEvent
from backend.app.models.question import Question
from backend.app.models.response import Response
from backend.app.models.survey import Survey
from backend.app.models.user import User
from backend.app.models.vote import Vote
from backend.app.services.analytics_service import compute_participation_over_time
from backend.app.services.consensus_service import get_survey_consensus
from backend.app.services.voting_service import calculate_response_counts
from backend.app.utils.time import ensure_utc, utcnow


def _is_survey_currently_active(survey, now):
    """Return True if a survey is published and within its active date window."""
    if survey.status != "published":
        return False
    start = ensure_utc(survey.start_date)
    end = ensure_utc(survey.end_date)
    if start is not None and now < start:
        return False
    if end is not None and now > end:
        return False
    return True


def _compute_engagement_rate(surveys, counts_by_survey):
    """Compute % of the user's published/closed surveys with at least one response."""
    published_or_closed = [s for s in surveys if s.status in ("published", "closed")]
    if not published_or_closed:
        return 0.0
    engaged = sum(1 for s in published_or_closed if counts_by_survey.get(s.id, 0) > 0)
    return round(
        (engaged / len(published_or_closed)) * PERCENTAGE_MULTIPLIER,
        STAT_ROUND_DECIMALS,
    )


def _compute_weekly_vote_metrics(survey_ids, now):
    """Compute votes per weekday (Mon-Sun, last 7 days) and week-over-week change %."""
    weekday_counts = [0] * DAYS_IN_WEEK
    week_start = now - timedelta(days=DAYS_IN_WEEK)
    prev_week_start = now - timedelta(days=DAYS_IN_WEEK * 2)

    vote_timestamps = (
        db.session.query(Response.submitted_at)
        .join(Vote, Vote.response_id == Response.id)
        .filter(
            Response.survey_id.in_(survey_ids),
            Response.submitted_at >= prev_week_start,
        )
        .all()
    )

    current_week_votes = 0
    prev_week_votes = 0
    for (submitted_at,) in vote_timestamps:
        ts = ensure_utc(submitted_at)
        if ts is None:
            continue
        if week_start <= ts <= now:
            current_week_votes += 1
            weekday_counts[ts.weekday()] += 1
        elif prev_week_start <= ts < week_start:
            prev_week_votes += 1

    if prev_week_votes == 0:
        votes_change_week_pct = None
    else:
        votes_change_week_pct = round(
            ((current_week_votes - prev_week_votes) / prev_week_votes)
            * PERCENTAGE_MULTIPLIER,
            STAT_ROUND_DECIMALS,
        )

    votes_per_weekday = [
        {
            "weekday": idx,
            "label": WEEKDAY_LABELS_FR[idx],
            "votes": weekday_counts[idx],
        }
        for idx in range(DAYS_IN_WEEK)
    ]
    return votes_per_weekday, votes_change_week_pct


def get_creator_overview_stats(user_id):
    """Return dashboard overview statistics for the authenticated creator."""
    uid = int(user_id)
    now = utcnow()
    surveys = (
        Survey.query.filter_by(creator_id=uid)
        .order_by(Survey.created_at.desc(), Survey.id.desc())
        .all()
    )
    survey_ids = [s.id for s in surveys]
    survey_by_id = {s.id: s for s in surveys}

    empty_weekdays = [
        {"weekday": idx, "label": WEEKDAY_LABELS_FR[idx], "votes": 0}
        for idx in range(DAYS_IN_WEEK)
    ]

    if not survey_ids:
        return {
            "total_surveys": 0,
            "active_surveys": 0,
            "total_participants": 0,
            "total_votes": 0,
            "engagement_rate": 0.0,
            "votes_change_week_pct": None,
            "votes_per_weekday": empty_weekdays,
            "recent_activity": [],
            "latest_results": [],
            "participation_trend": [],
        }

    counts_by_survey = calculate_response_counts(survey_ids)
    total_participants = sum(counts_by_survey.values())
    active_surveys = sum(1 for s in surveys if _is_survey_currently_active(s, now))
    engagement_rate = _compute_engagement_rate(surveys, counts_by_survey)

    total_votes = int(
        db.session.query(func.count(Vote.id))
        .join(Response, Vote.response_id == Response.id)
        .filter(Response.survey_id.in_(survey_ids))
        .scalar()
        or 0
    )

    votes_per_weekday, votes_change_week_pct = _compute_weekly_vote_metrics(
        survey_ids, now
    )

    events = (
        ActivityEvent.query.filter_by(user_id=uid)
        .order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
        .limit(STATS_RECENT_ACTIVITY_LIMIT)
        .all()
    )
    recent_activity = []
    for ev in events:
        ev_time = ensure_utc(ev.created_at)
        seconds_ago = max(0, int((now - ev_time).total_seconds())) if ev_time else 0
        survey_obj = survey_by_id.get(ev.survey_id)
        recent_activity.append(
            {
                "id": ev.id,
                "type": ev.type,
                "survey_id": ev.survey_id,
                "survey_title": survey_obj.title if survey_obj else None,
                "created_at": ev_time.isoformat() if ev_time else None,
                "seconds_ago": seconds_ago,
            }
        )

    non_draft_surveys = [s for s in surveys if s.status != "draft"]
    latest_results = []
    for survey in non_draft_surveys[:STATS_LATEST_RESULTS_LIMIT]:
        consensus = get_survey_consensus(survey.id, viewer_user_id=uid)
        latest_results.append(
            {
                "survey_id": survey.id,
                "title": survey.title,
                "status": survey.status,
                "response_count": counts_by_survey.get(survey.id, 0),
                "overall_consensus_score": consensus["overall_score"],
                "overall_classification": consensus["overall_classification"],
            }
        )

    cutoff = now - timedelta(days=STATS_TREND_DAYS)
    trend_responses = [
        resp
        for resp in Response.query.filter(Response.survey_id.in_(survey_ids)).all()
        if resp.submitted_at is not None and ensure_utc(resp.submitted_at) >= cutoff
    ]
    participation_trend = compute_participation_over_time(trend_responses)

    return {
        "total_surveys": len(surveys),
        "active_surveys": active_surveys,
        "total_participants": total_participants,
        "total_votes": total_votes,
        "engagement_rate": engagement_rate,
        "votes_change_week_pct": votes_change_week_pct,
        "votes_per_weekday": votes_per_weekday,
        "recent_activity": recent_activity,
        "latest_results": latest_results,
        "participation_trend": participation_trend,
    }


def _count_segment_metrics(is_demo_flag):
    """Compute real survey, response, vote, and bipolar question counts for demo or production."""
    surveys_q = Survey.query.filter(Survey.is_demo.is_(is_demo_flag))
    total_surveys = surveys_q.count()
    public_non_draft_surveys = surveys_q.filter(
        Survey.visibility == "public",
        Survey.status != "draft",
    ).count()
    active_public_surveys = surveys_q.filter(
        Survey.visibility == "public",
        Survey.status == "published",
    ).count()

    responses_count = int(
        db.session.query(func.count(Response.id))
        .join(Survey, Response.survey_id == Survey.id)
        .filter(Survey.is_demo.is_(is_demo_flag))
        .scalar()
        or 0
    )
    votes_count = int(
        db.session.query(func.count(Vote.id))
        .join(Response, Vote.response_id == Response.id)
        .join(Survey, Response.survey_id == Survey.id)
        .filter(Survey.is_demo.is_(is_demo_flag))
        .scalar()
        or 0
    )
    bipolar_questions_count = int(
        db.session.query(func.count(Question.id))
        .join(Survey, Question.survey_id == Survey.id)
        .filter(Survey.is_demo.is_(is_demo_flag), Question.question_type == "bipolar")
        .scalar()
        or 0
    )

    return {
        "surveys": total_surveys,
        "public_surveys": public_non_draft_surveys,
        "active_public_surveys": active_public_surveys,
        "responses": responses_count,
        "votes": votes_count,
        "bipolar_questions": bipolar_questions_count,
    }


def get_public_platform_stats():
    """Return real landing-page platform metrics with demo data separated."""
    production = _count_segment_metrics(False)
    demo = _count_segment_metrics(True)
    users_count = User.query.count()

    return {
        "users": users_count,
        "production": production,
        "demo": demo,
        "is_demo_separated": True,
        "totals_including_demo": {
            "users": users_count,
            "surveys": production["surveys"] + demo["surveys"],
            "responses": production["responses"] + demo["responses"],
            "votes": production["votes"] + demo["votes"],
        },
        "note": "Demo surveys (is_demo=true) are counted separately from production metrics.",
    }
