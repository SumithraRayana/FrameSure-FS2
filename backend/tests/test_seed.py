"""Demo data: loads automatically, and loading twice changes nothing."""
from sqlalchemy import text

from app.seed import DEFAULT_CATEGORIES, seed


def _counts(db):
    return (db.execute(text("SELECT count(*) FROM videos WHERE kind <> 'upload'")).scalar_one(),
            db.execute(text("SELECT count(*) FROM annotations")).scalar_one())


def test_seed_loads_three_clips_with_boxes_and_is_idempotent(client, db):
    seed()
    videos_after_first, boxes_after_first = _counts(db)
    assert videos_after_first == 3
    assert boxes_after_first > 0, "demo boxes must be present after a fresh start"
    kinds = {row[0] for row in db.execute(text("SELECT kind FROM videos WHERE kind <> 'upload'"))}
    assert kinds == {"test_cfr", "test_vfr", "demo"}
    names = {category["name"] for category in client.get("/categories").json()}
    assert set(DEFAULT_CATEGORIES) <= names

    seed()      # second start of the container
    assert _counts(db)[0] == 3


def test_seeded_clips_are_listed_ready_with_frame_counts(client):
    seed()
    listed = {video["kind"]: video for video in client.get("/videos").json() if video["kind"] != "upload"}
    assert listed["test_cfr"]["frame_count"] == 450 and listed["test_cfr"]["frame_rate_mode"] == "cfr"
    assert listed["test_vfr"]["frame_count"] == 249 and listed["test_vfr"]["frame_rate_mode"] == "vfr"
    assert listed["demo"]["processing_status"] == "ready" and listed["demo"]["frame_count"] > 0
