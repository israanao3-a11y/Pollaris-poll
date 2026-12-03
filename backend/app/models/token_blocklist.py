"""TokenBlocklist database model for JWT revocation on logout."""

from backend.app.config import JTI_MAX_LENGTH
from backend.app.extensions import db
from backend.app.utils.time import utcnow


class TokenBlocklist(db.Model):
    """Stores revoked JWT IDs (jti) until they expire."""

    __tablename__ = "token_blocklist"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(JTI_MAX_LENGTH), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )
