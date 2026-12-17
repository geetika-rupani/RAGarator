from __future__ import annotations

from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import app
from app.v2 import V2_VERSION
from app.v2.db.session import get_db


def test_v2_health_ok(client: TestClient):
    response = client.get("/api/v2/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": V2_VERSION, "database": "ok"}
    assert response.headers["X-Request-ID"]


def test_v2_health_reports_database_down():
    class BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    def _broken() -> Iterator[BrokenSession]:
        yield BrokenSession()

    app.dependency_overrides[get_db] = _broken
    try:
        response = TestClient(app).get("/api/v2/health")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"


def test_request_id_is_echoed(client: TestClient):
    response = client.get("/api/v2/health", headers={"X-Request-ID": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"


def test_v1_routes_untouched(client: TestClient):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["version"] == "1.0.0"
    assert "X-Request-ID" not in response.headers
