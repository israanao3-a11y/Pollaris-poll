"""Shared pytest fixtures using an isolated in-memory SQLite database."""

import pytest

from backend.app import create_app
from backend.app.extensions import db as _db
from backend.app.utils.rate_limit import login_rate_limiter


@pytest.fixture()
def app():
    """Create a Flask app configured for testing with a fresh in-memory database."""
    login_rate_limiter.reset()
    application = create_app("testing")
    with application.app_context():
        _db.create_all()
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    """Return a Flask test client bound to the test application."""
    return app.test_client()


@pytest.fixture()
def db_session(app):
    """Provide direct access to the SQLAlchemy session inside app context."""
    return _db.session
