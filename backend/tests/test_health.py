from contextlib import contextmanager

from fastapi.testclient import TestClient

from lektik_api.main import create_app


class HealthConnection:
    def execute(self, query: str) -> None:
        assert query == "SELECT 1"


class HealthPool:
    @contextmanager
    def connection(self):
        yield HealthConnection()


def test_health_checks_database_connection() -> None:
    app = create_app(pool=HealthPool())

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
