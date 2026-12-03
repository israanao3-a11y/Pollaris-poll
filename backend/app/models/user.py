"""User database model."""

from backend.app.config import (
    MAX_EMAIL_LENGTH,
    MAX_USERNAME_LENGTH,
    PASSWORD_HASH_MAX_LENGTH,
)
from backend.app.extensions import db
from backend.app.utils.time import utcnow


class User(db.Model):
    """Registered platform user who can create surveys and vote."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(MAX_USERNAME_LENGTH), nullable=False, index=True)
    email = db.Column(
        db.String(MAX_EMAIL_LENGTH),
        unique=True,
        nullable=False,
        index=True,
    )
    password_hash = db.Column(db.String(PASSWORD_HASH_MAX_LENGTH), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )

    surveys = db.relationship(
        "Survey",
        back_populates="creator",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    responses = db.relationship("Response", back_populates="user")

    def to_dict(self):
        """Serialize user fields safely (never exposing password_hash)."""
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
