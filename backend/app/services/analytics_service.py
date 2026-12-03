"""Analytics aggregation service built exclusively from persisted database records."""

from collections import Counter
import math
import re
import statistics

from backend.app.config import (
    ERROR_CODE_BLIND_HIDDEN,
    HISTOGRAM_BIN_COUNT,
    MAX_TOP_KEYWORDS,
    MIN_KEYWORD_LENGTH,
    PERCENTAGE_MULTIPLIER,
    STAT_ROUND_DECIMALS,
    STOPWORDS_EN_FR,
)
from backend.app.extensions import db
from backend.app.models.response import Response
from backend.app.models.survey import Survey
from backend.app.models.vote import Vote
from backend.app.utils.errors import ForbiddenError, NotFoundError
from backend.app.utils.time import ensure_utc


_WORD_PATTERN = re.compile(r"[a-zA-ZÀ-ÿ0-9]+")


def get_survey_for_analytics(survey_id, viewer_user_id=None):
    """Load survey and enforce private, draft, and blind-survey access rules."""
    survey = db.session.get(Survey, survey_id)
    if survey is None:
        raise NotFoundError("Survey not found.")

    is_creator = viewer_user_id is not None and survey.creator_id == int(viewer_user_id)
    if survey.visibility == "private" and not is_creator:
        raise ForbiddenError("Only the creator can view analytics for a private survey.")
    if survey.status == "draft" and not is_creator:
        raise ForbiddenError("Only the creator can view analytics for a draft survey.")
    if survey.is_blind and survey.status != "closed" and not is_creator:
        raise ForbiddenError(
            "Results for this blind survey are hidden until the survey is closed.",
            code=ERROR_CODE_BLIND_HIDDEN,
        )
    return survey


def normalize_bipolar_values(values, scale_min, scale_max):
    """Normalize raw bipolar values onto [0.0, 1.0] using (v - min) / (max - min)."""
    span = scale_max - scale_min
    if span <= 0:
        return []
    return [(v - scale_min) / span for v in values]


def extract_valid_bipolar_values(question, votes):
    """Filter numeric votes belonging strictly to [scale_min, scale_max]."""
    valid = []
    for vote in votes:
        val = vote.numeric_value
        if (
            val is not None
            and not isinstance(val, bool)
            and math.isfinite(val)
            and question.scale_min <= val <= question.scale_max
        ):
            valid.append(float(val))
    return valid


def build_histogram(values, scale_min, scale_max, bins=HISTOGRAM_BIN_COUNT):
    """Build equal-width histogram bins across [scale_min, scale_max]."""
    span = scale_max - scale_min
    bin_width = span / bins
    counts = [0] * bins
    total = len(values)

    for value in values:
        if value >= scale_max:
            idx = bins - 1
        else:
            idx = int((value - scale_min) / bin_width)
            idx = max(0, min(bins - 1, idx))
        counts[idx] += 1

    result = []
    for i in range(bins):
        bin_start = round(scale_min + i * bin_width, 4)
        bin_end = round(scale_min + (i + 1) * bin_width, 4)
        count = counts[i]
        pct = (
            round((count / total) * PERCENTAGE_MULTIPLIER, STAT_ROUND_DECIMALS)
            if total > 0
            else 0.0
        )
        result.append(
            {
                "bin_index": i,
                "bin_start": bin_start,
                "bin_end": bin_end,
                "count": count,
                "percentage": pct,
            }
        )
    return result


def compute_bipolar_stats(question, votes):
    """Compute summary stats, 10-bin histogram, and left/center/right distribution."""
    values = extract_valid_bipolar_values(question, votes)
    n = len(values)
    midpoint = (question.scale_min + question.scale_max) / 2.0
    histogram = build_histogram(values, question.scale_min, question.scale_max)

    if n == 0:
        return {
            "n": 0,
            "mean": None,
            "median": None,
            "std_dev": None,
            "min": None,
            "max": None,
            "midpoint": midpoint,
            "histogram": histogram,
            "distribution": {
                "left_count": 0,
                "center_count": 0,
                "right_count": 0,
                "left_percentage": 0.0,
                "center_percentage": 0.0,
                "right_percentage": 0.0,
            },
        }

    mean_val = round(sum(values) / n, STAT_ROUND_DECIMALS)
    median_val = round(statistics.median(values), STAT_ROUND_DECIMALS)
    std_dev_val = round(statistics.pstdev(values), STAT_ROUND_DECIMALS)
    min_val = round(min(values), STAT_ROUND_DECIMALS)
    max_val = round(max(values), STAT_ROUND_DECIMALS)

    left_count = sum(1 for v in values if v < midpoint)
    center_count = sum(1 for v in values if v == midpoint)
    right_count = sum(1 for v in values if v > midpoint)

    return {
        "n": n,
        "mean": mean_val,
        "median": median_val,
        "std_dev": std_dev_val,
        "min": min_val,
        "max": max_val,
        "midpoint": midpoint,
        "histogram": histogram,
        "distribution": {
            "left_count": left_count,
            "center_count": center_count,
            "right_count": right_count,
            "left_percentage": round((left_count / n) * PERCENTAGE_MULTIPLIER, STAT_ROUND_DECIMALS),
            "center_percentage": round((center_count / n) * PERCENTAGE_MULTIPLIER, STAT_ROUND_DECIMALS),
            "right_percentage": round((right_count / n) * PERCENTAGE_MULTIPLIER, STAT_ROUND_DECIMALS),
        },
    }


def compute_choice_stats(question, votes):
    """Compute counts, percentages, and tied winners for multiple_choice or yes_no."""
    valid_option_ids = {opt.id for opt in question.options}
    filtered_votes = [v for v in votes if v.option_id in valid_option_ids]

    counts_by_option = Counter(v.option_id for v in filtered_votes)
    respondent_ids = {v.response_id for v in filtered_votes}
    n_respondents = len(respondent_ids)
    total_selections = len(filtered_votes)

    option_stats = []
    for opt in question.options:
        count = counts_by_option.get(opt.id, 0)
        pct = (
            round((count / n_respondents) * PERCENTAGE_MULTIPLIER, STAT_ROUND_DECIMALS)
            if n_respondents > 0
            else 0.0
        )
        option_stats.append(
            {
                "option_id": opt.id,
                "text": opt.text,
                "count": count,
                "percentage": pct,
            }
        )

    max_count = max((item["count"] for item in option_stats), default=0)
    most_selected = (
        [item for item in option_stats if item["count"] == max_count]
        if max_count > 0
        else []
    )

    return {
        "n_respondents": n_respondents,
        "total_selections": total_selections,
        "options": option_stats,
        "most_selected": most_selected,
        "is_tie": len(most_selected) > 1,
    }


def compute_ranking_stats(question, votes):
    """Compute average rank and priority ordering for a ranking question."""
    valid_option_ids = {opt.id for opt in question.options}
    option_count = len(valid_option_ids)
    ranks_by_option = {opt.id: [] for opt in question.options}

    for vote in votes:
        if (
            vote.option_id in valid_option_ids
            and vote.numeric_value is not None
            and math.isfinite(vote.numeric_value)
            and 1 <= vote.numeric_value <= option_count
        ):
            ranks_by_option[vote.option_id].append(float(vote.numeric_value))

    respondent_ids = {
        v.response_id
        for v in votes
        if v.option_id in valid_option_ids and v.numeric_value is not None
    }

    option_stats = []
    for opt in question.options:
        ranks = ranks_by_option[opt.id]
        avg_rank = (
            round(sum(ranks) / len(ranks), STAT_ROUND_DECIMALS)
            if ranks
            else None
        )
        option_stats.append(
            {
                "option_id": opt.id,
                "text": opt.text,
                "average_rank": avg_rank,
                "vote_count": len(ranks),
                "_position": opt.position,
            }
        )

    priority_order = sorted(
        option_stats,
        key=lambda item: (
            item["average_rank"] is None,
            item["average_rank"] if item["average_rank"] is not None else float("inf"),
            item["_position"],
        ),
    )
    for item in option_stats:
        item.pop("_position", None)

    return {
        "n_respondents": len(respondent_ids),
        "options": option_stats,
        "priority_order": priority_order,
    }


def compute_open_ended_stats(votes, responses_by_id):
    """Return anonymized text answers and FR/EN stopword-filtered keyword frequencies."""
    answers = []
    word_counter = Counter()

    ordered_votes = sorted(
        (v for v in votes if v.text_value and v.text_value.strip()),
        key=lambda v: v.id,
    )
    for vote in ordered_votes:
        text = vote.text_value.strip()
        resp = responses_by_id.get(vote.response_id)
        submitted_at = (
            ensure_utc(resp.submitted_at).isoformat()
            if resp and resp.submitted_at
            else None
        )
        answers.append({"text": text, "submitted_at": submitted_at})

        for token in _WORD_PATTERN.findall(text.lower()):
            if len(token) >= MIN_KEYWORD_LENGTH and token not in STOPWORDS_EN_FR:
                word_counter[token] += 1

    keyword_frequency = [
        {"keyword": word, "count": count}
        for word, count in word_counter.most_common(MAX_TOP_KEYWORDS)
    ]

    return {
        "n": len(answers),
        "answers": answers,
        "keyword_frequency": keyword_frequency,
    }


def compute_participation_over_time(responses):
    """Aggregate response counts per UTC calendar day."""
    counts_by_day = Counter()
    for resp in responses:
        if resp.submitted_at is not None:
            day_str = ensure_utc(resp.submitted_at).date().isoformat()
            counts_by_day[day_str] += 1

    return [
        {"date": day, "count": counts_by_day[day]}
        for day in sorted(counts_by_day.keys())
    ]


def get_survey_results(survey_id, viewer_user_id=None):
    """Assemble full chart-ready analytics for every question in a survey."""
    survey = get_survey_for_analytics(survey_id, viewer_user_id=viewer_user_id)
    responses = Response.query.filter_by(survey_id=survey.id).all()
    responses_by_id = {resp.id: resp for resp in responses}

    all_votes = (
        db.session.query(Vote)
        .join(Response, Vote.response_id == Response.id)
        .filter(Response.survey_id == survey.id)
        .all()
    )
    votes_by_question = {}
    for vote in all_votes:
        votes_by_question.setdefault(vote.question_id, []).append(vote)

    question_results = []
    for question in survey.questions:
        q_votes = votes_by_question.get(question.id, [])
        base = {
            "question_id": question.id,
            "text": question.text,
            "question_type": question.question_type,
            "position": question.position,
            "is_required": question.is_required,
        }
        if question.question_type == "bipolar":
            base.update(
                {
                    "left_label": question.left_label,
                    "right_label": question.right_label,
                    "scale_min": question.scale_min,
                    "scale_max": question.scale_max,
                    "stats": compute_bipolar_stats(question, q_votes),
                }
            )
        elif question.question_type in ("multiple_choice", "yes_no"):
            base["stats"] = compute_choice_stats(question, q_votes)
        elif question.question_type == "ranking":
            base["stats"] = compute_ranking_stats(question, q_votes)
        elif question.question_type == "open_ended":
            base["stats"] = compute_open_ended_stats(q_votes, responses_by_id)

        question_results.append(base)

    return {
        "survey": survey.to_dict(include_questions=False, response_count=len(responses)),
        "total_responses": len(responses),
        "participation_over_time": compute_participation_over_time(responses),
        "questions": question_results,
    }
