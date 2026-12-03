"""Consensus scoring and polarization indicator service for bipolar questions."""

import statistics

from backend.app.config import (
    BIMODALITY_COEFFICIENT_THRESHOLD,
    CONSENSUS_HIGH_THRESHOLD,
    CONSENSUS_MAX_SCORE,
    CONSENSUS_MIN_SCORE,
    CONSENSUS_MODERATE_THRESHOLD,
    MIN_RESPONSES_FOR_POLARIZATION,
    POLARIZATION_MAX_CENTER_SHARE,
    POLARIZATION_MIN_CLUSTER_SHARE,
    STAT_ROUND_DECIMALS,
)
from backend.app.extensions import db
from backend.app.models.response import Response
from backend.app.models.vote import Vote
from backend.app.services.analytics_service import (
    compute_bipolar_stats,
    extract_valid_bipolar_values,
    get_survey_for_analytics,
    normalize_bipolar_values,
)


def classify_consensus(score):
    """Classify a consensus score [0, 100] into high, moderate, low, or no_data."""
    if score is None:
        return "no_data"
    if score >= CONSENSUS_HIGH_THRESHOLD:
        return "high"
    if score >= CONSENSUS_MODERATE_THRESHOLD:
        return "moderate"
    return "low"


def compute_consensus_score(normalized_values):
    """Compute consensus = clamp(100 * (1 - 2 * pstdev), 0, 100) on [0, 1] values."""
    if not normalized_values:
        return None, None
    pop_std = statistics.pstdev(normalized_values)
    raw = CONSENSUS_MAX_SCORE * (1.0 - 2.0 * pop_std)
    clamped = max(CONSENSUS_MIN_SCORE, min(CONSENSUS_MAX_SCORE, raw))
    return round(clamped, STAT_ROUND_DECIMALS), round(pop_std, 4)


def compute_polarization_indicator(values, scale_min, scale_max, distribution):
    """Compute Sarle's Bimodality Coefficient and cluster-split polarization indicator.

    This is strictly a statistical indicator (not proof of causation or group intent).
    Only computed when n >= MIN_RESPONSES_FOR_POLARIZATION (30).
    """
    n = len(values)
    if n < MIN_RESPONSES_FOR_POLARIZATION:
        return {
            "status": "insufficient_data",
            "min_required": MIN_RESPONSES_FOR_POLARIZATION,
            "current_n": n,
            "bimodality_coefficient": None,
            "is_polarized_indicator": False,
            "method": "sarle_bimodality_coefficient_and_cluster_split",
            "note": (
                f"Polarization indicator requires at least {MIN_RESPONSES_FOR_POLARIZATION} "
                "responses."
            ),
        }

    norm = normalize_bipolar_values(values, scale_min, scale_max)
    mean_u = sum(norm) / n
    m2 = sum((u - mean_u) ** 2 for u in norm) / n

    if m2 == 0.0:
        bc = 0.0
    else:
        std_u = m2 ** 0.5
        m3 = sum((u - mean_u) ** 3 for u in norm) / n
        m4 = sum((u - mean_u) ** 4 for u in norm) / n
        skewness = m3 / (std_u ** 3)
        kurtosis = m4 / (std_u ** 4)
        excess_kurtosis = kurtosis - 3.0

        # Sample-size-corrected Sarle's Bimodality Coefficient
        correction = 3.0 * ((n - 1) ** 2) / ((n - 2) * (n - 3))
        denominator = excess_kurtosis + correction
        bc = ((skewness ** 2) + 1.0) / denominator if denominator > 0 else 0.0

    bc_rounded = round(bc, 4)
    left_share = distribution["left_count"] / n
    right_share = distribution["right_count"] / n
    center_share = distribution["center_count"] / n

    has_two_clusters = (
        left_share >= POLARIZATION_MIN_CLUSTER_SHARE
        and right_share >= POLARIZATION_MIN_CLUSTER_SHARE
        and center_share <= POLARIZATION_MAX_CENTER_SHARE
    )
    is_polarized = bc > BIMODALITY_COEFFICIENT_THRESHOLD and has_two_clusters

    status = "polarized_indication" if is_polarized else "not_polarized"
    return {
        "status": status,
        "min_required": MIN_RESPONSES_FOR_POLARIZATION,
        "current_n": n,
        "bimodality_coefficient": bc_rounded,
        "bimodality_threshold": BIMODALITY_COEFFICIENT_THRESHOLD,
        "two_cluster_split": has_two_clusters,
        "is_polarized_indicator": is_polarized,
        "method": "sarle_bimodality_coefficient_and_cluster_split",
        "note": (
            "Indicator suggests a bimodal split between left and right sides, not proof of group polarization."
            if is_polarized
            else "Indicator does not show a clear bimodal two-cluster split."
        ),
    }


def _build_interpretation(n, score, classification, polarization):
    """Generate a plain-language interpretation grounded strictly in computed metrics."""
    if n == 0 or score is None:
        return "No responses recorded yet for this question."
    if n == 1:
        return (
            "Only 1 response recorded; consensus score is 100 by definition (zero spread), "
            "which does not yet indicate group agreement."
        )
    if classification == "high":
        return (
            f"High consensus ({score}/100): responses cluster tightly around the average position."
        )
    if classification == "moderate":
        return (
            f"Moderate consensus ({score}/100): responses lean toward a shared zone with moderate spread."
        )
    if polarization["is_polarized_indicator"]:
        return (
            f"Low consensus ({score}/100) with a bimodal polarization indicator: "
            "responses cluster on opposing sides of the spectrum."
        )
    if polarization["status"] == "insufficient_data":
        return (
            f"Low consensus ({score}/100) indicating wide dispersion across the spectrum "
            f"(sample size n={n} is below {MIN_RESPONSES_FOR_POLARIZATION} to assess polarization)."
        )
    return (
        f"Low consensus ({score}/100) with broad dispersion across the spectrum rather than two opposing clusters."
    )


def compute_question_consensus(question, votes):
    """Compute full consensus and polarization report for one bipolar question."""
    bipolar_stats = compute_bipolar_stats(question, votes)
    values = extract_valid_bipolar_values(question, votes)
    norm_values = normalize_bipolar_values(
        values, question.scale_min, question.scale_max
    )

    score, norm_std_dev = compute_consensus_score(norm_values)
    classification = classify_consensus(score)
    polarization = compute_polarization_indicator(
        values=values,
        scale_min=question.scale_min,
        scale_max=question.scale_max,
        distribution=bipolar_stats["distribution"],
    )

    return {
        "question_id": question.id,
        "text": question.text,
        "left_label": question.left_label,
        "right_label": question.right_label,
        "scale_min": question.scale_min,
        "scale_max": question.scale_max,
        "n": bipolar_stats["n"],
        "score": score,
        "classification": classification,
        "mean": bipolar_stats["mean"],
        "median": bipolar_stats["median"],
        "std_dev": bipolar_stats["std_dev"],
        "normalized_std_dev": norm_std_dev,
        "distribution": bipolar_stats["distribution"],
        "polarization": polarization,
        "interpretation": _build_interpretation(
            bipolar_stats["n"], score, classification, polarization
        ),
    }


def get_survey_consensus(survey_id, viewer_user_id=None):
    """Return consensus & polarization metrics per bipolar question and survey-level summary."""
    survey = get_survey_for_analytics(survey_id, viewer_user_id=viewer_user_id)
    bipolar_questions = [q for q in survey.questions if q.question_type == "bipolar"]

    all_votes = (
        db.session.query(Vote)
        .join(Response, Vote.response_id == Response.id)
        .filter(Response.survey_id == survey.id)
        .all()
    )
    votes_by_question = {}
    for vote in all_votes:
        votes_by_question.setdefault(vote.question_id, []).append(vote)

    question_reports = [
        compute_question_consensus(q, votes_by_question.get(q.id, []))
        for q in bipolar_questions
    ]

    valid_scores = [r["score"] for r in question_reports if r["score"] is not None]
    overall_score = (
        round(sum(valid_scores) / len(valid_scores), STAT_ROUND_DECIMALS)
        if valid_scores
        else None
    )

    return {
        "survey_id": survey.id,
        "title": survey.title,
        "bipolar_question_count": len(bipolar_questions),
        "overall_score": overall_score,
        "overall_classification": classify_consensus(overall_score),
        "questions": question_reports,
    }
