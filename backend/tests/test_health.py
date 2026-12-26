def test_health_reports_api_and_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "api": "ok", "database": "ok"}


def test_health_is_503_when_the_database_is_unreachable(client):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core.database import get_db
    from app.main import app

    dead_engine = create_engine("postgresql+psycopg://nobody:nothing@127.0.0.1:1/none")

    def broken_db():
        with Session(dead_engine) as session:
            yield session

    app.dependency_overrides[get_db] = broken_db
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "api": "ok", "database": "unreachable"}


def test_openapi_lists_every_required_path(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths["/videos"]) >= {"post"}
    assert set(paths["/videos/{video_id}/boxes"]) == {"get", "post", "patch", "delete"}
    assert "get" in paths["/videos/{video_id}/export"]
    assert "get" in paths["/health"]
