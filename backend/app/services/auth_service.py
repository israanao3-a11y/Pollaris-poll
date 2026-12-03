"""Authentication and JWT blocklist business logic."""

from datetime import datetime, timezone
from flask_jwt_extended import create_access_token
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from backend.app.extensions import db
from backend.app.models.token_blocklist import TokenBlocklist
from backend.app.models.user import User
from backend.app.utils.errors import ConflictError, UnauthorizedError


INVALID_CREDENTIALS_MESSAGE = "Invalid email or password."


def register_user(username, email, password):
    """Create a new user with a hashed password and return (user, access_token)."""
    existing = User.query.filter(func.lower(User.email) == email.lower()).first()
    if existing is not None:
        raise ConflictError("An account with this email already exists.")

    user = User(
        username=username,
        email=email.lower(),
        password_hash=generate_password_hash(password),
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ConflictError("An account with this email already exists.") from exc

    access_token = create_access_token(identity=str(user.id))
    return user, access_token


def authenticate_user(email, password):
    """Verify credentials without leaking whether the email exists."""
    user = User.query.filter(func.lower(User.email) == email.lower()).first()
    if user is None or not check_password_hash(user.password_hash, password):
        raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)

    access_token = create_access_token(identity=str(user.id))
    return user, access_token


def get_user_by_id(user_id):
    """Fetch a user by primary key or raise UnauthorizedError if missing."""
    user = db.session.get(User, int(user_id))
    if user is None:
        raise UnauthorizedError("Authenticated user no longer exists.")
    return user


def revoke_token(jti, exp_timestamp):
    """Persist a JWT ID in the blocklist until its expiration timestamp."""
    existing = TokenBlocklist.query.filter_by(jti=jti).first()
    if existing is not None:
        return

    expires_at = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
    entry = TokenBlocklist(jti=jti, expires_at=expires_at)
    db.session.add(entry)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()


def is_token_revoked(jti):
    """Return True if the given JWT ID is present in the blocklist."""
    return (
        db.session.query(TokenBlocklist.id).filter_by(jti=jti).first() is not None
    )
