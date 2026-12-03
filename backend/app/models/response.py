"""Response database model."""

from sqlalchemy import Index, text

from backend.app.config import TOKEN_HASH_LENGTH
from backend.app.extensions import db
from backend.app.utils.time import utcnow


class Response(db.Model):
    """A participant's submission to a survey, linking to individual votes."""

    __tablename__ = "responses"
    __table_args__ = (
        Index(
            "uq_responses_survey_user",
            "survey_id",
            "user_id",
            unique=True,
            sqlite_where=text("user_id IS NOT NULL"),
            postgresql_where=text("user_id IS NOT NULL"),
        ),
        Index(
            "uq_responses_survey_token",
            "survey_id",
            "participation_token_hash",
            unique=True,
            sqlite_where=text("participation_token_hash IS NOT NULL"),
            postgresql_where=text("participation_token_hash IS NOT NULL"),
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(
        db.Integer,
        db.ForeignKey("surveys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    participation_token_hash = db.Column(
        db.String(TOKEN_HASH_LENGTH), nullable=True, index=True
    )
    submitted_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )

    survey = db.relationship("Survey", back_populates="responses")
    user = db.relationship("User", back_populates="responses")
    votes = db.relationship(
        "Vote",
        back_populates="response",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self):
        """Serialize response summary without exposing sensitive hashes."""
        return {
            "id": self.id,
            "survey_id": self.survey_id,
            "user_id": self.user_id,
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
        }
