"""Shared request parsing and validation helpers."""

from flask import request

from backend.app.utils.errors import BadRequestError


def get_json_body():
    """Parse and validate that the request contains a JSON object."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise BadRequestError("Request body must be a valid JSON object.")
    return payload
