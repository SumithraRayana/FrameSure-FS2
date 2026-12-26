"""Test setup: a throw-away PostgreSQL database and data directory.

The tests run against real PostgreSQL (not SQLite) because the guarantees we
care about (composite foreign key, CHECK constraints, row locks) are
database features. The schema is created by running the Alembic migration, so
the migration itself is tested too.
"""
import os
import shutil
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

TEST_DATABASE_NAME = "framesure_test"
BACKEND_DIR = Path(__file__).resolve().parents[1]
SAMPLE_DATA = BACKEND_DIR.parent / "sample_data"

_base_url = make_url(os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://framesure:framesure@localhost:5432/framesure"))
_test_url = _base_url.set(database=TEST_DATABASE_NAME)
_data_dir = Path(tempfile.mkdtemp(prefix="framesure_test_data_"))

# Must be set BEFORE anything imports app.core.database (the engine is built at import).
os.environ["DATABASE_URL"] = _test_url.render_as_string(hide_password=False)
os.environ["DATA_DIR"] = str(_data_dir)


def _recreate_test_database() -> None:
    admin = create_engine(_base_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE_NAME} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {TEST_DATABASE_NAME}"))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def _database():
    from alembic import command
    from alembic.config import Config

    _recreate_test_database()
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")
    yield
    from app.core.database import engine
    engine.dispose()
    shutil.rmtree(_data_dir, ignore_errors=True)


@pytest.fixture(scope="session")
def client(_database):
    from fastapi.testclient import TestClient

    from app.main import app
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db(_database):
    from app.core.database import SessionLocal
    with SessionLocal() as session:
        yield session


def upload(client, path: Path, content_type: str = "video/mp4"):
    with path.open("rb") as handle:
        return client.post("/videos", files={"file": (path.name, handle, content_type)})


@pytest.fixture(scope="session")
def cfr_video(client) -> dict:
    response = upload(client, SAMPLE_DATA / "test_cfr_30000_1001.mp4")
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture(scope="session")
def vfr_video(client) -> dict:
    response = upload(client, SAMPLE_DATA / "test_vfr.mp4")
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture(autouse=True)
def _clean_boxes(_database):
    """Each test starts with zero boxes; videos are kept (ingest is the slow part)."""
    yield
    from app.core.database import engine
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM annotations"))


def make_box(client, video_id: int, **overrides) -> dict:
    body = {"frame_index": 10, "label": "boat", "x": 100.5, "y": 50.25, "width": 120.0, "height": 80.0}
    body.update(overrides)
    response = client.post(f"/videos/{video_id}/boxes", json=body)
    assert response.status_code == 201, response.text
    return response.json()
