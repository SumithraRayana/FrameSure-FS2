"""Upload validation and the frame manifest, checked against an independent ffprobe run."""
import hashlib
from fractions import Fraction
from pathlib import Path

from sqlalchemy import text

from app.video_processing.probe import probe_frame_pts
from tests.conftest import SAMPLE_DATA, upload

CFR_CLIP = SAMPLE_DATA / "test_cfr_30000_1001.mp4"
VFR_CLIP = SAMPLE_DATA / "test_vfr.mp4"


def _video_count(db) -> int:
    return db.execute(text("SELECT count(*) FROM videos")).scalar_one()


def test_valid_upload_returns_id_and_frame_count(cfr_video):
    assert isinstance(cfr_video["id"], int)
    assert cfr_video["frame_count"] == len(probe_frame_pts(CFR_CLIP)) == 450
    assert cfr_video["processing_status"] == "ready"
    assert (cfr_video["width"], cfr_video["height"]) == (640, 360)


def test_cfr_clip_is_exactly_30000_over_1001(client, cfr_video):
    assert cfr_video["nominal_fps"] == "30000/1001"
    assert cfr_video["frame_rate_mode"] == "cfr"
    manifest = client.get(f"/videos/{cfr_video['id']}/frames").json()
    gaps = {b - a for a, b in zip(manifest["pts"], manifest["pts"][1:])}
    assert gaps == {1001} and manifest["time_base"] == "1/30000"


def test_vfr_clip_has_really_variable_gaps(client, vfr_video):
    assert vfr_video["frame_rate_mode"] == "vfr"
    assert vfr_video["max_frame_gap_ms"] > 3 * vfr_video["min_frame_gap_ms"]
    manifest = client.get(f"/videos/{vfr_video['id']}/frames").json()
    gaps = {b - a for a, b in zip(manifest["pts"], manifest["pts"][1:])}
    assert len(gaps) >= 5


def test_manifest_timestamps_are_real_pts_not_index_over_fps(client, vfr_video):
    manifest = client.get(f"/videos/{vfr_video['id']}/frames").json()
    ffprobe_pts = probe_frame_pts(VFR_CLIP)
    assert manifest["pts"] == ffprobe_pts
    time_base = Fraction(manifest["time_base"])
    assert manifest["timestamps"] == [float(pts * time_base) for pts in ffprobe_pts]
    # The naive formula index / average_fps is wrong for most frames of this clip.
    naive_wrong = sum(
        1 for index, seconds in enumerate(manifest["timestamps"])
        if abs(index / vfr_video["average_fps"] - seconds) > 0.010)
    assert naive_wrong > manifest["frame_count"] // 2


def test_frame_image_matches_stored_checksum_and_headers(client, vfr_video):
    meta = client.get(f"/videos/{vfr_video['id']}/frames/137").json()
    image = client.get(f"/videos/{vfr_video['id']}/frames/137/image")
    assert image.status_code == 200 and image.headers["content-type"] == "image/jpeg"
    assert image.headers["x-frame-index"] == "137"
    assert int(image.headers["x-frame-pts"]) == meta["pts"]
    assert hashlib.sha256(image.content).hexdigest() == meta["checksum"] == image.headers["x-frame-checksum"]
    assert image.content[:2] == b"\xff\xd8"          # JPEG magic bytes
    # A reset database reuses ids; a browser-cached picture would then be the wrong frame.
    assert image.headers["cache-control"] == "no-store"


def test_frame_out_of_range_is_a_clear_422(client, cfr_video):
    response = client.get(f"/videos/{cfr_video['id']}/frames/450/image")
    assert response.status_code == 422
    assert "0..449" in response.json()["detail"]
    assert client.get(f"/videos/{cfr_video['id']}/frames/-1").status_code == 422


def test_unknown_video_is_404(client):
    assert client.get("/videos/999999").status_code == 404
    assert client.get("/videos/999999/frames/0/image").status_code == 404


def test_wrong_extension_is_rejected_with_415(client, db, tmp_path):
    before = _video_count(db)
    notes = tmp_path / "notes.txt"
    notes.write_text("this is not a video")
    response = upload(client, notes, "text/plain")
    assert response.status_code == 415
    assert ".mp4" in response.json()["detail"]
    assert _video_count(db) == before


def test_garbage_with_video_extension_is_rejected_with_422(client, db, tmp_path):
    before = _video_count(db)
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(b"not really an mp4 " * 500)
    response = upload(client, fake)
    assert response.status_code == 422
    assert "could not be read as a video" in response.json()["detail"]
    assert _video_count(db) == before


def test_truncated_video_leaves_nothing_behind(client, db, tmp_path):
    """Cut the file in the middle of its header: ffprobe must refuse it cleanly."""
    before = _video_count(db)
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(CFR_CLIP.read_bytes()[:3000])
    response = upload(client, broken)
    assert response.status_code == 422
    assert _video_count(db) == before
    data_dir = Path(__import__("os").environ["DATA_DIR"])
    assert list((data_dir / "tmp").glob("*")) == []


def test_empty_file_is_rejected(client, tmp_path):
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    assert upload(client, empty).status_code == 422


def test_path_traversal_file_name_is_harmless(client, tmp_path):
    with CFR_CLIP.open("rb") as handle:
        response = client.post("/videos", files={"file": ("../../etc/evil.mp4", handle, "video/mp4")})
    assert response.status_code == 201
    video = response.json()
    assert "/" not in video["original_filename"] and ".." not in video["original_filename"]
    assert client.delete(f"/videos/{video['id']}").status_code == 204
    assert client.get(f"/videos/{video['id']}").status_code == 404
