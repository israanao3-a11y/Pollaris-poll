"""Health check endpoint blueprint."""

from flask import Blueprint, jsonify
from sqlalchemy import text

from backend.app.extensions import db


health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Verify that the application and database connection are operational."""
    db.session.execute(text("SELECT 1"))
    return jsonify({"status": "ok", "database": "connected"}), 200
