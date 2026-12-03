"""Wave creation and longitudinal opinion evolution analytics service."""

from backend.app.config import MAX_SURVEY_TITLE_LENGTH, STAT_ROUND_DECIMALS
from backend.app.extensions import db
from backend.app.models.option import Option
from backend.app.models.question import Question
from backend.app.models.response import Response
from backend.app.models.survey import Survey
from backend.app.models.vote import Vote
from backend.app.services.analytics_service import (
    compute_bipolar_stats,
    extract_valid_bipolar_values,
    get_survey_for_analytics,
    normalize_bipolar_values,
)
from backend.app.services.consensus_service import compute_consensus_score
from backend.app.services.voting_service import calculate_response_counts
from backend.app.utils.errors import ForbiddenError, NotFoundError
from backend.app.utils.time import ensure_utc


def _find_root_survey(survey):
    """Walk parent_survey_id pointers up to the root survey (cycle-safe)."""
    visited = {survey.id}
    current = survey
    while current.parent_survey_id is not None:
        if current.parent_survey_id in visited:
            break
        parent = db.session.get(Survey, current.parent_survey_id)
        if parent is None:
            break
        visited.add(parent.id)
        current = parent
    return current


def create_survey_wave(survey_id, user_id, data):
    """Create a new dated draft wave copying all questions/options under the root survey."""
    source = db.session.get(Survey, survey_id)
    if source is None:
        raise NotFoundError("Survey not found.")
    if source.creator_id != int(user_id):
        raise ForbiddenError("Only the survey creator can create a new wave.")

    root = _find_root_survey(source)
    wave_label = data["wave_label"]
    default_title = f"{root.title} ({wave_label})"[:MAX_SURVEY_TITLE_LENGTH]
    title = data.get("title") or default_title

    new_wave = Survey(
        creator_id=int(user_id),
        title=title,
        description=source.description,
        category=source.category,
        cover_image_url=source.cover_image_url,
        visibility=source.visibility,
        status="draft",
        is_anonymous=source.is_anonymous,
        is_blind=source.is_blind,
        one_response_per_user=source.one_response_per_user,
        start_date=data.get("start_date"),
        end_date=data.get("end_date"),
        parent_survey_id=root.id,
        wave_label=wave_label,
        is_demo=source.is_demo,
    )
    db.session.add(new_wave)
    db.session.flush()

    for q in source.questions:
        copied_q = Question(
            survey_id=new_wave.id,
            text=q.text,
            question_type=q.question_type,
            is_required=q.is_required,
            left_label=q.left_label,
            right_label=q.right_label,
            scale_min=q.scale_min,
            scale_max=q.scale_max,
            position=q.position,
        )
        for opt in q.options:
            copied_q.options.append(Option(text=opt.text, position=opt.position))
        new_wave.questions.append(copied_q)

    db.session.commit()
    return new_wave


def _is_wave_accessible(wave, viewer_user_id):
    """Check whether a wave in the chain can be included for this viewer."""
    is_creator = viewer_user_id is not None and wave.creator_id == int(viewer_user_id)
    if is_creator:
        return True
    if wave.visibility == "private" or wave.status == "draft":
        return False
    if wave.is_blind and wave.status != "closed":
        return False
    return True


def _round_delta(curr, prev):
    """Compute curr - prev rounded, or None if either metric is None."""
    if curr is None or prev is None:
        return None
    return round(curr - prev, STAT_ROUND_DECIMALS)


def get_opinion_evolution(survey_id, viewer_user_id=None):
    """Analyze opinion & participation evolution across all waves of the same root survey."""
    target = get_survey_for_analytics(survey_id, viewer_user_id=viewer_user_id)
    root = _find_root_survey(target)

    chain_candidates = [root] + Survey.query.filter_by(parent_survey_id=root.id).all()
    accessible_waves = [w for w in chain_candidates if _is_wave_accessible(w, viewer_user_id)]

    ordered_waves = sorted(
        accessible_waves,
        key=lambda w: (
            ensure_utc(w.start_date or w.created_at),
            ensure_utc(w.created_at),
            w.id,
        ),
    )

    counts_by_wave = calculate_response_counts([w.id for w in ordered_waves])

    participation_evolution = []
    prev_count = None
    for wave in ordered_waves:
        cnt = counts_by_wave.get(wave.id, 0)
        participation_evolution.append(
            {
                "wave_id": wave.id,
                "wave_label": wave.wave_label or "Initial",
                "title": wave.title,
                "status": wave.status,
                "start_date": wave.start_date.isoformat() if wave.start_date else None,
                "end_date": wave.end_date.isoformat() if wave.end_date else None,
                "response_count": cnt,
                "delta_from_previous": (cnt - prev_count) if prev_count is not None else None,
            }
        )
        prev_count = cnt

    if len(ordered_waves) <= 1:
        return {
            "status": "only_one_wave",
            "message": "Only one wave is available; at least two waves are required to compare evolution.",
            "root_survey_id": root.id,
            "wave_count": len(ordered_waves),
            "participation_evolution": participation_evolution,
            "questions": [],
            "excluded": [],
        }

    # Fetch all votes across ordered waves in one query
    wave_ids = [w.id for w in ordered_waves]
    all_votes = (
        db.session.query(Vote, Response.survey_id)
        .join(Response, Vote.response_id == Response.id)
        .filter(Response.survey_id.in_(wave_ids))
        .all()
    )
    votes_by_question = {}
    for vote, _sid in all_votes:
        votes_by_question.setdefault(vote.question_id, []).append(vote)

    baseline = ordered_waves[0]
    wave_questions_by_pos = [
        {q.position: q for q in w.questions} for w in ordered_waves
    ]
    baseline_positions = {q.position for q in baseline.questions}

    compatible_questions = []
    excluded = []

    for base_q in baseline.questions:
        pos = base_q.position
        matched = [base_q]
        mismatch_reason = None

        for w_idx in range(1, len(ordered_waves)):
            wave = ordered_waves[w_idx]
            candidate = wave_questions_by_pos[w_idx].get(pos)
            if candidate is None:
                mismatch_reason = (
                    f"Missing question at position {pos} in wave {wave.id}."
                )
                break
            if candidate.question_type != base_q.question_type:
                mismatch_reason = (
                    f"Question type mismatch at position {pos} in wave {wave.id}: "
                    f"expected '{base_q.question_type}', found '{candidate.question_type}'."
                )
                break
            if candidate.text.strip() != base_q.text.strip():
                mismatch_reason = (
                    f"Question text mismatch at position {pos} in wave {wave.id}."
                )
                break
            if candidate.question_type == "bipolar" and (
                candidate.scale_min != base_q.scale_min
                or candidate.scale_max != base_q.scale_max
            ):
                mismatch_reason = (
                    f"Scale mismatch at position {pos} in wave {wave.id}: "
                    f"expected [{base_q.scale_min}, {base_q.scale_max}], "
                    f"found [{candidate.scale_min}, {candidate.scale_max}]."
                )
                break
            matched.append(candidate)

        if mismatch_reason is not None:
            excluded.append(
                {
                    "position": pos,
                    "text": base_q.text,
                    "question_type": base_q.question_type,
                    "reason": mismatch_reason,
                }
            )
            continue

        # Build per-wave metrics for this compatible question
        wave_series = []
        deltas = []
        for wave, q_obj in zip(ordered_waves, matched):
            q_votes = votes_by_question.get(q_obj.id, [])
            if q_obj.question_type == "bipolar":
                b_stats = compute_bipolar_stats(q_obj, q_votes)
                norm_vals = normalize_bipolar_values(
                    extract_valid_bipolar_values(q_obj, q_votes),
                    q_obj.scale_min,
                    q_obj.scale_max,
                )
                consensus_score, _ = compute_consensus_score(norm_vals)
                entry = {
                    "wave_id": wave.id,
                    "wave_label": wave.wave_label or "Initial",
                    "question_id": q_obj.id,
                    "n": b_stats["n"],
                    "mean": b_stats["mean"],
                    "median": b_stats["median"],
                    "std_dev": b_stats["std_dev"],
                    "consensus_score": consensus_score,
                    "histogram": b_stats["histogram"],
                }
            else:
                q_resp_ids = {v.response_id for v in q_votes}
                entry = {
                    "wave_id": wave.id,
                    "wave_label": wave.wave_label or "Initial",
                    "question_id": q_obj.id,
                    "n": len(q_resp_ids),
                    "mean": None,
                    "median": None,
                    "std_dev": None,
                    "consensus_score": None,
                    "histogram": None,
                }

            if wave_series:
                prev = wave_series[-1]
                deltas.append(
                    {
                        "from_wave_id": prev["wave_id"],
                        "to_wave_id": entry["wave_id"],
                        "n_delta": entry["n"] - prev["n"],
                        "mean_delta": _round_delta(entry["mean"], prev["mean"]),
                        "median_delta": _round_delta(entry["median"], prev["median"]),
                        "std_dev_delta": _round_delta(entry["std_dev"], prev["std_dev"]),
                        "consensus_delta": _round_delta(
                            entry["consensus_score"], prev["consensus_score"]
                        ),
                    }
                )
            wave_series.append(entry)

        compatible_questions.append(
            {
                "position": pos,
                "text": base_q.text,
                "question_type": base_q.question_type,
                "left_label": base_q.left_label,
                "right_label": base_q.right_label,
                "scale_min": base_q.scale_min,
                "scale_max": base_q.scale_max,
                "waves": wave_series,
                "deltas": deltas,
            }
        )

    # Report extra questions in later waves that did not exist in baseline
    for w_idx in range(1, len(ordered_waves)):
        wave = ordered_waves[w_idx]
        for q_obj in wave.questions:
            if q_obj.position not in baseline_positions:
                excluded.append(
                    {
                        "position": q_obj.position,
                        "text": q_obj.text,
                        "question_type": q_obj.question_type,
                        "reason": (
                            f"Extra question at position {q_obj.position} in wave {wave.id} "
                            "is not present in baseline wave."
                        ),
                    }
                )

    return {
        "status": "ok",
        "root_survey_id": root.id,
        "wave_count": len(ordered_waves),
        "participation_evolution": participation_evolution,
        "questions": compatible_questions,
        "excluded": excluded,
    }
