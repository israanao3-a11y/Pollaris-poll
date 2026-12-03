"""Authentication API routes: register, login, current user, and logout."""

from flask import Blueprint, jsonify, make_response, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from backend.app.services.auth_service import (
    authenticate_user,
    get_user_by_id,
    register_user,
    revoke_token,
)
from backend.app.utils.rate_limit import login_rate_limiter
from backend.app.utils.schemas import LoginSchema, RegisterSchema
from backend.app.utils.validators import get_json_body


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

_register_schema = RegisterSchema()
_login_schema = LoginSchema()


@auth_bp.post("/register")
def register():
    """Register a new user account and issue a JWT access token."""
    data = _register_schema.load(get_json_body())
    user, access_token = register_user(
        username=data["username"],
        email=data["email"],
        password=data["password"],
    )
    return jsonify({"user": user.to_dict(), "access_token": access_token}), 201


@auth_bp.post("/login")
def login():
    """Authenticate an existing user and issue a JWT access token."""
    client_ip = request.remote_addr or "unknown"
    allowed, retry_after = login_rate_limiter.check(client_ip)
    if not allowed:
        resp = make_response(
            jsonify(
                {
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Too many login attempts. Please try again later.",
                    }
                }
            ),
            429,
        )
        resp.headers["Retry-After"] = str(retry_after)
        return resp

    data = _login_schema.load(get_json_body())
    user, access_token = authenticate_user(
        email=data["email"],
        password=data["password"],
    )
    return jsonify({"user": user.to_dict(), "access_token": access_token}), 200


@auth_bp.get("/me")
@jwt_required()
def get_current_user():
    """Return the profile of the currently authenticated user."""
    user = get_user_by_id(get_jwt_identity())
    return jsonify({"user": user.to_dict()}), 200


@auth_bp.post("/logout")
@jwt_required()
def logout():
    """Revoke the caller's current JWT by storing its jti in the blocklist."""
    jwt_payload = get_jwt()
    revoke_token(jti=jwt_payload["jti"], exp_timestamp=jwt_payload["exp"])
    return jsonify({"message": "Successfully logged out."}), 200
