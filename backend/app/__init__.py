"""Polaris application factory."""

import os
from dotenv import load_dotenv
from flask import Flask

from backend.app.config import CONFIG_BY_NAME
from backend.app.extensions import cors, db, jwt
from backend.app import models  # noqa: F401
from backend.app.routes.analytics import analytics_bp
from backend.app.routes.auth import auth_bp
from backend.app.routes.health import health_bp
from backend.app.routes.questions import questions_bp
from backend.app.routes.responses import responses_bp
from backend.app.routes.surveys import surveys_bp
from backend.app.services.auth_service import is_token_revoked
from backend.app.utils.errors import register_error_handlers, register_jwt_handlers


def create_app(config_name=None):
    """Create and configure a Flask application instance."""
    load_dotenv()
    env_name = config_name or os.getenv("FLASK_ENV", "development")
    config_cls = CONFIG_BY_NAME.get(env_name, CONFIG_BY_NAME["development"])

    app = Flask(__name__)
    app.config.from_object(config_cls)

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    register_error_handlers(app)
    register_jwt_handlers(jwt)

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload):
        return is_token_revoked(jwt_payload["jti"])

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(surveys_bp)
    app.register_blueprint(questions_bp)
    app.register_blueprint(responses_bp)
    app.register_blueprint(analytics_bp)

    return app
