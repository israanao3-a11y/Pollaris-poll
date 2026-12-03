"""Tests for Phase 2 database models, constraints, indexes, and cascades."""

from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from backend.app.config import DEFAULT_SCALE_MAX, DEFAULT_SCALE_MIN
from backend.app.models import (
    Option,
    Question,
    Response,
    Survey,
    TokenBlocklist,
    User,
    Vote,
)


def _make_user(db_session, email="alice@example.com", username="alice"):
    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash("StrongPass123"),
    )
    db_session.add(user)
    db_session.flush()
    return user


def _make_survey(db_session, creator, **kwargs):
    defaults = {
        "creator_id": creator.id,
        "title": "Work Culture Poll",
        "visibility": "public",
        "status": "draft",
    }
    defaults.update(kwargs)
    survey = Survey(**defaults)
    db_session.add(survey)
    db_session.flush()
    return survey


def test_user_unique_email_constraint(db_session):
    """Duplicate user emails are rejected at the database level."""
    _make_user(db_session, email="dup@example.com", username="user1")
    db_session.commit()

    with pytest.raises(IntegrityError):
        _make_user(db_session, email="dup@example.com", username="user2")
        db_session.commit()
    db_session.rollback()


def test_question_scale_and_bipolar_constraints(db_session):
    """Questions enforce scale_min < scale_max and bipolar labels at DB level."""
    user = _make_user(db_session)
    survey = _make_survey(db_session, user)

    bad_scale = Question(
        survey_id=survey.id,
        text="Bad scale",
        question_type="bipolar",
        left_label="Left",
        right_label="Right",
        scale_min=100,
        scale_max=100,
        position=0,
    )
    db_session.add(bad_scale)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    missing_labels = Question(
        survey_id=survey.id,
        text="Missing bipolar labels",
        question_type="bipolar",
        left_label=None,
        right_label="Office",
        scale_min=DEFAULT_SCALE_MIN,
        scale_max=DEFAULT_SCALE_MAX,
        position=0,
    )
    db_session.add(missing_labels)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_survey_date_check_constraint(db_session):
    """Surveys enforce end_date > start_date at DB level."""
    user = _make_user(db_session)
    now = datetime.now(timezone.utc)
    bad_survey = Survey(
        creator_id=user.id,
        title="Invalid Dates",
        start_date=now,
        end_date=now - timedelta(days=1),
    )
    db_session.add(bad_survey)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_response_partial_unique_indexes(db_session):
    """Unique (survey_id, user_id) and (survey_id, token) apply only when non-null."""
    user = _make_user(db_session)
    survey = _make_survey(db_session, user, status="published")

    # Multiple anonymous responses with NULL user_id and distinct tokens are allowed
    r_anon_1 = Response(survey_id=survey.id, user_id=None, participation_token_hash="hash1")
    r_anon_2 = Response(survey_id=survey.id, user_id=None, participation_token_hash="hash2")
    db_session.add_all([r_anon_1, r_anon_2])
    db_session.commit()

    # Duplicate participation_token_hash in same survey is rejected
    r_anon_dup = Response(survey_id=survey.id, user_id=None, participation_token_hash="hash1")
    db_session.add(r_anon_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Logged-in user can submit once, second time rejected by DB unique index
    r_user_1 = Response(survey_id=survey.id, user_id=user.id)
    db_session.add(r_user_1)
    db_session.commit()

    r_user_2 = Response(survey_id=survey.id, user_id=user.id)
    db_session.add(r_user_2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_vote_unique_constraints(db_session):
    """Votes enforce uniqueness per (response, question, option) and single null-option vote."""
    user = _make_user(db_session)
    survey = _make_survey(db_session, user, status="published")
    q_bipolar = Question(
        survey_id=survey.id,
        text="Work mode",
        question_type="bipolar",
        left_label="Remote",
        right_label="Office",
        position=0,
    )
    q_mc = Question(
        survey_id=survey.id,
        text="Tools",
        question_type="multiple_choice",
        position=1,
    )
    db_session.add_all([q_bipolar, q_mc])
    db_session.flush()

    opt = Option(question_id=q_mc.id, text="Python", position=0)
    db_session.add(opt)
    db_session.flush()

    resp = Response(survey_id=survey.id, user_id=user.id)
    db_session.add(resp)
    db_session.flush()

    v1 = Vote(response_id=resp.id, question_id=q_bipolar.id, numeric_value=42.0)
    db_session.add(v1)
    db_session.commit()

    # Second vote for same bipolar question in same response fails
    v1_dup = Vote(response_id=resp.id, question_id=q_bipolar.id, numeric_value=80.0)
    db_session.add(v1_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Duplicate (response_id, question_id, option_id) fails
    v2 = Vote(response_id=resp.id, question_id=q_mc.id, option_id=opt.id)
    db_session.add(v2)
    db_session.commit()

    v2_dup = Vote(response_id=resp.id, question_id=q_mc.id, option_id=opt.id)
    db_session.add(v2_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_cascade_deletes_and_wave_self_reference(db_session):
    """Deleting a survey cascades to questions, options, responses, and votes."""
    user = _make_user(db_session)
    wave1 = _make_survey(db_session, user, title="Wave 1", wave_label="Q1")
    wave2 = _make_survey(
        db_session,
        user,
        title="Wave 2",
        parent_survey_id=wave1.id,
        wave_label="Q2",
    )
    q = Question(
        survey_id=wave1.id,
        text="Preference?",
        question_type="yes_no",
        position=0,
    )
    db_session.add(q)
    db_session.flush()

    opt = Option(question_id=q.id, text="Oui", position=0)
    db_session.add(opt)
    db_session.flush()

    resp = Response(survey_id=wave1.id, user_id=user.id)
    db_session.add(resp)
    db_session.flush()

    vote = Vote(response_id=resp.id, question_id=q.id, option_id=opt.id)
    db_session.add(vote)
    db_session.commit()

    assert wave2.parent_survey_id == wave1.id
    q_id, opt_id, resp_id, vote_id = q.id, opt.id, resp.id, vote.id

    db_session.delete(wave1)
    db_session.commit()

    assert db_session.get(Question, q_id) is None
    assert db_session.get(Option, opt_id) is None
    assert db_session.get(Response, resp_id) is None
    assert db_session.get(Vote, vote_id) is None

    # Wave 2 should remain with parent_survey_id set to NULL
    db_session.refresh(wave2)
    assert wave2.parent_survey_id is None


def test_token_blocklist_model(db_session):
    """TokenBlocklist stores unique jti entries."""
    now = datetime.now(timezone.utc)
    entry = TokenBlocklist(jti="abc-123", expires_at=now + timedelta(hours=1))
    db_session.add(entry)
    db_session.commit()

    dup = TokenBlocklist(jti="abc-123", expires_at=now + timedelta(hours=1))
    db_session.add(dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
