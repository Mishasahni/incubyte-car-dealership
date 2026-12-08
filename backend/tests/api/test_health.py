"""GET /health: a public liveness check used by Docker, CI smoke tests and hosting platforms."""

from sqlalchemy.exc import OperationalError

from app.db.session import get_db


def test_health_reports_ok_when_the_database_answers(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_needs_no_authentication(client):
    response = client.get("/health")

    assert "WWW-Authenticate" not in response.headers


class _UnreachableDatabaseSession:
    def execute(self, *args, **kwargs):
        raise OperationalError("select 1", {}, Exception("connection refused"))

    def close(self) -> None:
        pass


def test_health_returns_503_without_details_when_the_database_is_down(client, test_app):
    def unreachable_db():
        yield _UnreachableDatabaseSession()

    test_app.dependency_overrides[get_db] = unreachable_db
    try:
        response = client.get("/health")
    finally:
        test_app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unreachable"}
    assert "connection refused" not in response.text
