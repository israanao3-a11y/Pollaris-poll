"""Survey database model."""

from sqlalchemy import CheckConstraint

from backend.app.config import (
    MAX_COVER_URL_LENGTH,
    MAX_SURVEY_CATEGORY_LENGTH,
    MAX_SURVEY_TITLE_LENGTH,
    MAX_WAVE_LABEL_LENGTH,
    SURVEY_ENUM_MAX_LENGTH,
)
from backend.app.extensions import db
from backend.app.utils.time import utcnow


class Survey(db.Model):
    """Polling survey supporting waves, visibility, blind mode, and scheduling."""

    __tablename__ = "surveys"
    __table_args__ = (
        CheckConstraint(
            "visibility IN ('public', 'private')",
            name="ck_surveys_visibility",
        ),
        CheckConstraint(
            "status IN ('draft', 'published', 'closed')",
            name="ck_surveys_status",
        ),
        CheckConstraint(
            "start_date IS NULL OR end_date IS NULL OR end_date > start_date",
            name="ck_surveys_dates",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    creator_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(MAX_SURVEY_TITLE_LENGTH), nullable=False)
    description = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(MAX_SURVEY_CATEGORY_LENGTH), nullable=True, index=True)
    cover_image_url = db.Column(db.String(MAX_COVER_URL_LENGTH), nullable=True)
    visibility = db.Column(
        db.String(SURVEY_ENUM_MAX_LENGTH), nullable=False, default="public", index=True
    )
    status = db.Column(
        db.String(SURVEY_ENUM_MAX_LENGTH), nullable=False, default="draft", index=True
    )
    is_anonymous = db.Column(db.Boolean, nullable=False, default=False)
    is_blind = db.Column(db.Boolean, nullable=False, default=False)
    one_response_per_user = db.Column(db.Boolean, nullable=False, default=True)
    start_date = db.Column(db.DateTime(timezone=True), nullable=True)
    end_date = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        index=True,
    )
    published_at = db.Column(db.DateTime(timezone=True), nullable=True)
    parent_survey_id = db.Column(
        db.Integer,
        db.ForeignKey("surveys.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    wave_label = db.Column(db.String(MAX_WAVE_LABEL_LENGTH), nullable=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False)

    creator = db.relationship("User", back_populates="surveys")
    questions = db.relationship(
        "Question",
        back_populates="survey",
        cascade="all, delete-orphan",
        order_by="Question.position",
        passive_deletes=True,
    )
    responses = db.relationship(
        "Response",
        back_populates="survey",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    parent_survey = db.relationship(
        "Survey",
        remote_side=[id],
        backref="child_waves",
    )

    def to_dict(self, include_questions=False, response_count=None):
        """Serialize survey metadata and optional nested questions."""
        data = {
            "id": self.id,
            "creator_id": self.creator_id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "cover_image_url": self.cover_image_url,
            "visibility": self.visibility,
            "status": self.status,
            "is_anonymous": self.is_anonymous,
            "is_blind": self.is_blind,
            "one_response_per_user": self.one_response_per_user,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "parent_survey_id": self.parent_survey_id,
            "wave_label": self.wave_label,
            "is_demo": self.is_demo,
        }
        if response_count is not None:
            data["response_count"] = response_count
        if include_questions:
            data["questions"] = [question.to_dict() for question in self.questions]
        return data
