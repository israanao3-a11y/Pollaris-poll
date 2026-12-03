"""Question database model."""

from sqlalchemy import CheckConstraint, Index

from backend.app.config import (
    DEFAULT_SCALE_MAX,
    DEFAULT_SCALE_MIN,
    MAX_LABEL_LENGTH,
    MAX_QUESTION_TEXT_LENGTH,
    QUESTION_TYPE_MAX_LENGTH,
)
from backend.app.extensions import db


class Question(db.Model):
    """A single question belonging to a survey (bipolar, choice, yes/no, ranking, open)."""

    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint(
            "question_type IN ('bipolar', 'multiple_choice', 'yes_no', 'ranking', 'open_ended')",
            name="ck_questions_type",
        ),
        CheckConstraint(
            "scale_min < scale_max",
            name="ck_questions_scale_bounds",
        ),
        CheckConstraint(
            "question_type != 'bipolar' OR (left_label IS NOT NULL AND right_label IS NOT NULL)",
            name="ck_questions_bipolar_labels",
        ),
        Index("ix_questions_survey_position", "survey_id", "position"),
    )

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(
        db.Integer,
        db.ForeignKey("surveys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text = db.Column(db.String(MAX_QUESTION_TEXT_LENGTH), nullable=False)
    question_type = db.Column(db.String(QUESTION_TYPE_MAX_LENGTH), nullable=False)
    is_required = db.Column(db.Boolean, nullable=False, default=True)
    left_label = db.Column(db.String(MAX_LABEL_LENGTH), nullable=True)
    right_label = db.Column(db.String(MAX_LABEL_LENGTH), nullable=True)
    scale_min = db.Column(db.Integer, nullable=False, default=DEFAULT_SCALE_MIN)
    scale_max = db.Column(db.Integer, nullable=False, default=DEFAULT_SCALE_MAX)
    position = db.Column(db.Integer, nullable=False, default=0)

    survey = db.relationship("Survey", back_populates="questions")
    options = db.relationship(
        "Option",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="Option.position",
        passive_deletes=True,
    )
    votes = db.relationship(
        "Vote",
        back_populates="question",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self):
        """Serialize question fields along with ordered options."""
        return {
            "id": self.id,
            "survey_id": self.survey_id,
            "text": self.text,
            "question_type": self.question_type,
            "is_required": self.is_required,
            "left_label": self.left_label,
            "right_label": self.right_label,
            "scale_min": self.scale_min,
            "scale_max": self.scale_max,
            "position": self.position,
            "options": [option.to_dict() for option in self.options],
        }
