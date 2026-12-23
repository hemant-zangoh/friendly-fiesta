"""Security response-header contract checks for CAST-50."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.errors import register_error_handlers
from backend.app.core.security import (
    API_SECURITY_HEADERS,
    register_security_headers,
)
from backend.app.main import app


client = TestClient(app)


def assert_security_headers(response):
    assert response.headers["Content-Security-Policy"] == (
        "default-src 'none'; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'none'"
    )
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Permissions-Policy"] == (
        "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    )


class TestSecurityHeaders:
    def test_success_response_has_all_security_headers(self):
        response = client.get("/api/v1/health/live")

        assert response.status_code == 200
        assert_security_headers(response)

    def test_pagination_success_preserves_api_contract(self):
        response = client.get("/api/v1/samples", params={"limit": 2})

        assert response.status_code == 200
        assert response.json()["items"] == ["sample-0001", "sample-0002"]
        assert_security_headers(response)

    def test_not_found_error_has_all_security_headers(self):
        response = client.get(
            "/api/v1/missing", headers={"X-Request-ID": "security-404"}
        )

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"
        assert response.json()["request_id"] == "security-404"
        assert response.headers["X-Request-ID"] == "security-404"
        assert_security_headers(response)

    def test_validation_error_has_all_security_headers(self):
        response = client.get(
            "/api/v1/samples",
            params={"limit": 0},
            headers={"X-Request-ID": "security-422"},
        )

        assert response.status_code == 422
        assert response.json()["code"] == "validation_error"
        assert response.json()["request_id"] == "security-422"
        assert response.headers["X-Request-ID"] == "security-422"
        assert_security_headers(response)

    def test_handled_unexpected_error_has_all_security_headers(self):
        error_app = FastAPI()
        register_error_handlers(error_app)
        register_security_headers(error_app)

        @error_app.get("/unexpected")
        def unexpected() -> dict:
            raise RuntimeError("expected test failure")

        error_response = TestClient(error_app).get("/unexpected")

        assert error_response.status_code == 500
        assert error_response.json()["code"] == "internal_error"
        assert_security_headers(error_response)

    def test_production_settings_do_not_weaken_policy(self):
        settings = Settings.from_environ({"ENVIRONMENT": "production"})

        assert settings.is_production is True
        assert settings.debug is False
        assert settings.provider_integrations_enabled is False
        assert API_SECURITY_HEADERS["X-Content-Type-Options"] == "nosniff"
        assert API_SECURITY_HEADERS["X-Frame-Options"] == "DENY"
        assert API_SECURITY_HEADERS["Referrer-Policy"] == "no-referrer"
