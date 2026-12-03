"""Option database model."""

from sqlalchemy import Index

from backend.app.config import MAX_OPTION_TEXT_LENGTH
from backend.app.extensions import db


class Option(db.Model):
    """Selectable choice for multiple_choice, yes_no, and ranking questions."""

    __tablename__ = "options"
    __table_args__ = (
        Index("ix_options_question_position", "question_id", "position"),
    )

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text = db.Column(db.String(MAX_OPTION_TEXT_LENGTH), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)

    question = db.relationship("Question", back_populates="options")
    votes = db.relationship(
        "Vote",
        back_populates="option",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self):
        """Serialize option fields."""
        return {
            "id": self.id,
            "question_id": self.question_id,
            "text": self.text,
            "position": self.position,
        }
