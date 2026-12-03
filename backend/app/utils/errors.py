"""Consistent JSON error classes and global Flask/JWT error handlers."""

from flask import jsonify
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from backend.app.config import (
    ERROR_CODE_BAD_REQUEST,
    ERROR_CODE_CONFLICT,
    ERROR_CODE_FORBIDDEN,
    ERROR_CODE_INTERNAL,
    ERROR_CODE_NOT_FOUND,
    ERROR_CODE_TOKEN_EXPIRED,
    ERROR_CODE_TOKEN_INVALID,
    ERROR_CODE_TOKEN_REVOKED,
    ERROR_CODE_UNAUTHORIZED,
    ERROR_CODE_VALIDATION,
)


class APIError(Exception):
    """Base exception for structured API errors."""

    status_code = 400
    code = ERROR_CODE_BAD_REQUEST

    def __init__(self, message, status_code=None, code=None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class BadRequestError(APIError):
    """Raised when the request payload or parameters are invalid."""

    status_code = 400
    code = ERROR_CODE_BAD_REQUEST


class UnauthorizedError(APIError):
    """Raised when authentication fails or credentials are missing."""

    status_code = 401
    code = ERROR_CODE_UNAUTHORIZED


class ForbiddenError(APIError):
    """Raised when an authenticated user lacks permission."""

    status_code = 403
    code = ERROR_CODE_FORBIDDEN


class NotFoundError(APIError):
    """Raised when a requested resource does not exist."""

    status_code = 404
    code = ERROR_CODE_NOT_FOUND


class ConflictError(APIError):
    """Raised when a write conflicts with existing state or constraints."""

    status_code = 409
    code = ERROR_CODE_CONFLICT


def error_response(code, message, status_code):
    """Build a consistent JSON error payload."""
    return jsonify({"error": {"code": code, "message": message}}), status_code


def _format_marshmallow_errors(messages):
    """Flatten Marshmallow error dicts/lists into a single readable message."""
    if isinstance(messages, dict):
        parts = []
        for field, value in messages.items():
            parts.append(f"{field}: {_format_marshmallow_errors(value)}")
        return "; ".join(parts)
    if isinstance(messages, list):
        return ", ".join(_format_marshmallow_errors(item) for item in messages)
    return str(messages)


def register_error_handlers(app):
    """Register global JSON error handlers on the Flask application."""

    @app.errorhandler(APIError)
    def handle_api_error(err):
        return error_response(err.code, err.message, err.status_code)

    @app.errorhandler(ValidationError)
    def handle_validation_error(err):
        return error_response(
            ERROR_CODE_VALIDATION,
            _format_marshmallow_errors(err.messages),
            400,
        )

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(_err):
        return error_response(
            ERROR_CODE_CONFLICT,
            "Database constraint violation.",
            409,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        code = err.name.upper().replace(" ", "_") if err.name else ERROR_CODE_BAD_REQUEST
        return error_response(code, err.description or "HTTP error.", err.code or 400)

    @app.errorhandler(Exception)
    def handle_unexpected_error(_err):
        return error_response(
            ERROR_CODE_INTERNAL,
            "An unexpected internal error occurred.",
            500,
        )


def register_jwt_handlers(jwt_manager):
    """Configure Flask-JWT-Extended error callbacks to match API error format."""

    @jwt_manager.expired_token_loader
    def expired_token_callback(_jwt_header, _jwt_payload):
        return error_response(ERROR_CODE_TOKEN_EXPIRED, "Token has expired.", 401)

    @jwt_manager.invalid_token_loader
    def invalid_token_callback(reason):
        return error_response(
            ERROR_CODE_TOKEN_INVALID,
            f"Invalid token: {reason}",
            401,
        )

    @jwt_manager.unauthorized_loader
    def missing_token_callback(reason):
        return error_response(
            ERROR_CODE_UNAUTHORIZED,
            f"Authentication required: {reason}",
            401,
        )

    @jwt_manager.revoked_token_loader
    def revoked_token_callback(_jwt_header, _jwt_payload):
        return error_response(ERROR_CODE_TOKEN_REVOKED, "Token has been revoked.", 401)
