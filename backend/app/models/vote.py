"""Vote database model."""

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, text

from backend.app.config import MAX_BIPOLAR_EXPLANATION_LENGTH, MAX_OPEN_ENDED_LENGTH
from backend.app.extensions import db


class Vote(db.Model):
    """Atomic answer row within a Response for a specific Question."""

    __tablename__ = "votes"
    __table_args__ = (
        UniqueConstraint(
            "response_id",
            "question_id",
            "option_id",
            name="uq_votes_response_question_option",
        ),
        Index(
            "uq_votes_response_question_null_option",
            "response_id",
            "question_id",
            unique=True,
            sqlite_where=text("option_id IS NULL"),
            postgresql_where=text("option_id IS NULL"),
        ),
        CheckConstraint(
            f"explanation IS NULL OR length(explanation) <= {MAX_BIPOLAR_EXPLANATION_LENGTH}",
            name="ck_votes_explanation_length",
        ),
        CheckConstraint(
            f"text_value IS NULL OR length(text_value) <= {MAX_OPEN_ENDED_LENGTH}",
            name="ck_votes_text_value_length",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    response_id = db.Column(
        db.Integer,
        db.ForeignKey("responses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    option_id = db.Column(
        db.Integer,
        db.ForeignKey("options.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    numeric_value = db.Column(db.Float, nullable=True)
    text_value = db.Column(db.Text, nullable=True)
    explanation = db.Column(db.String(MAX_BIPOLAR_EXPLANATION_LENGTH), nullable=True)

    response = db.relationship("Response", back_populates="votes")
    question = db.relationship("Question", back_populates="votes")
    option = db.relationship("Option", back_populates="votes")
