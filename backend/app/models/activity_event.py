"""ActivityEvent database model for tracking creator-relevant platform events."""

from sqlalchemy import CheckConstraint

from backend.app.config import ACTIVITY_TYPE_MAX_LENGTH
from backend.app.extensions import db
from backend.app.utils.time import utcnow


class ActivityEvent(db.Model):
    """Records survey lifecycle, response, and decision passport events for a user."""

    __tablename__ = "activity_events"
    __table_args__ = (
        CheckConstraint(
            "type IN ('survey_published', 'survey_closed', 'response_received', 'decision_passport_generated')",
            name="ck_activity_events_type",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type = db.Column(db.String(ACTIVITY_TYPE_MAX_LENGTH), nullable=False, index=True)
    survey_id = db.Column(
        db.Integer,
        db.ForeignKey("surveys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        index=True,
    )

    survey = db.relationship("Survey")
