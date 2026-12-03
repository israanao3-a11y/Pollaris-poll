"""Tests for Phase 1 foundation: app factory, config, health, and error format."""

from backend.app.utils.errors import BadRequestError


def test_health_endpoint(client):
    """GET /api/health returns 200 and reports database connectivity."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data == {"status": "ok", "database": "connected"}


def test_not_found_returns_consistent_error_json(client):
    """Unknown routes return consistent {"error": {"code", "message"}} JSON."""
    response = client.get("/api/nonexistent-endpoint")
    assert response.status_code == 404
    data = response.get_json()
    assert "error" in data
    assert set(data["error"].keys()) == {"code", "message"}
    assert data["error"]["code"] == "NOT_FOUND"


def test_custom_api_error_handler(app, client):
    """APIError exceptions serialize to the standard error envelope."""

    @app.get("/api/test-error")
    def trigger_error():
        raise BadRequestError("Sample bad request.")

    response = client.get("/api/test-error")
    assert response.status_code == 400
    assert response.get_json() == {
        "error": {"code": "BAD_REQUEST", "message": "Sample bad request."}
    }
