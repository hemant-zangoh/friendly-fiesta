"""API contract checks for the CAST-22 versioned REST foundation.

Verifies OpenAPI exposure, health endpoints, request correlation, the
normalized error envelope, bounded pagination, and the idempotency
convention. Uses only the dependencies pinned in backend/requirements.txt.
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.core.pagination import (
    MAX_PAGE_SIZE,
    clamp_limit,
    decode_cursor,
    encode_cursor,
)
from backend.app.core.errors import ApiError
from backend.app.main import app

client = TestClient(app)


class TestOpenApi:
    def test_openapi_document_exposes_v1_foundation_routes(self):
        response = client.get("/openapi.json")
        assert response.status_code == 200
        document = response.json()
        assert document["info"]["title"] == "Interview OS API"
        assert document["info"]["version"] == "1.0.0"
        for path in ("/api/v1/health/live", "/api/v1/health/ready", "/api/v1/samples"):
            assert path in document["paths"]


class TestHealth:
    def test_liveness_reports_ok(self):
        response = client.get("/api/v1/health/live")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    def test_readiness_reports_ready_after_migration_chain(self):
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}


class TestRequestCorrelation:
    def test_request_id_is_generated_when_absent(self):
        response = client.get("/api/v1/health/live")
        assert response.headers.get("X-Request-ID")

    def test_request_id_is_echoed_when_supplied(self):
        response = client.get("/api/v1/health/live", headers={"X-Request-ID": "req-123"})
        assert response.headers["X-Request-ID"] == "req-123"

    def test_error_envelope_carries_the_request_id(self):
        response = client.get(
            "/api/v1/samples", headers={"X-Request-ID": "req-err"}, params={"limit": 0}
        )
        assert response.status_code == 422
        assert response.json()["request_id"] == "req-err"


class TestErrorEnvelope:
    def test_validation_error_is_normalized_without_echoing_input(self):
        response = client.get("/api/v1/samples", params={"limit": "abc"})
        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "validation_error"
        assert body["details"], "validation details must be present"
        for detail in body["details"]:
            assert set(detail) == {"loc", "type", "msg"}
        assert "abc" not in str(body["details"])

    def test_unknown_route_returns_not_found_envelope(self):
        response = client.get("/api/v1/does-not-exist")
        assert response.status_code == 404
        body = response.json()
        assert body["code"] == "not_found"
        assert body["request_id"]

    def test_method_not_allowed_is_normalized(self):
        response = client.post("/api/v1/health/live")
        assert response.status_code == 405
        assert response.json()["code"] == "method_not_allowed"


class TestPaginationContract:
    def test_default_page_is_bounded_and_exposes_next_cursor(self):
        body = client.get("/api/v1/samples").json()
        assert len(body["items"]) == 20
        assert body["limit"] == 20
        assert body["next_cursor"]

    def test_oversized_limit_is_clamped_not_rejected(self):
        body = client.get("/api/v1/samples", params={"limit": 5000}).json()
        assert body["limit"] == MAX_PAGE_SIZE
        assert len(body["items"]) == MAX_PAGE_SIZE
        assert body["next_cursor"], "more rows remain after the first page"

    def test_cursor_walks_pages_without_overlap(self):
        seen = []
        cursor = None
        for _ in range(4):
            params = {"limit": 40}
            if cursor:
                params["cursor"] = cursor
            body = client.get("/api/v1/samples", params=params).json()
            seen.extend(body["items"])
            cursor = body["next_cursor"]
            if cursor is None:
                break
        assert seen == sorted(seen)
        assert len(seen) == len(set(seen))

    def test_invalid_cursor_is_rejected(self):
        response = client.get("/api/v1/samples", params={"cursor": "not-a-cursor"})
        assert response.status_code == 400
        assert response.json()["code"] == "invalid_cursor"

    def test_cursor_round_trip_is_stable(self):
        token = encode_cursor("row-42")
        assert decode_cursor(token) == "row-42"
        assert clamp_limit(0) == 1
        assert clamp_limit(MAX_PAGE_SIZE + 1) == MAX_PAGE_SIZE
        with pytest.raises(ApiError) as raised:
            decode_cursor("###")
        assert raised.value.status_code == 400


class TestIdempotencyConvention:
    def test_safe_repeat_requests_are_stable_with_idempotency_key(self):
        headers = {"Idempotency-Key": "idem-1"}
        first = client.get("/api/v1/samples", headers=headers)
        second = client.get("/api/v1/samples", headers=headers)
        assert first.status_code == second.status_code == 200
        assert first.json() == second.json()
