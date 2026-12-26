"""Box create / read / update / delete and every way a bad request is refused."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.conftest import SAMPLE_DATA, make_box, upload


def test_create_returns_id_and_exact_frame_identity(client, vfr_video):
    frame = client.get(f"/videos/{vfr_video['id']}/frames/137").json()
    box = make_box(client, vfr_video["id"], frame_index=137)
    assert box["id"] > 0 and box["version"] == 1
    assert box["frame_index"] == 137
    assert box["frame_pts"] == frame["pts"]
    assert box["frame_checksum"] == frame["checksum"]
    assert box["label"] == "boat"


def test_saved_box_reloads_with_identical_numbers(client, cfr_video):
    sent = {"frame_index": 411, "label": "ship", "x": 12.34, "y": 56.78, "width": 123.45, "height": 67.89}
    created = make_box(client, cfr_video["id"], **sent)
    reloaded = client.get(f"/videos/{cfr_video['id']}/boxes", params={"frame": 411}).json()
    assert len(reloaded) == 1 and reloaded[0]["id"] == created["id"]
    for key, value in sent.items():
        assert reloaded[0][key] == value          # exact equality: no rounding, no drift


def test_box_stays_on_its_frame_and_not_on_neighbours(client, cfr_video):
    make_box(client, cfr_video["id"], frame_index=411)
    for neighbour in (410, 412):
        assert client.get(f"/videos/{cfr_video['id']}/boxes", params={"frame": neighbour}).json() == []
    assert len(client.get(f"/videos/{cfr_video['id']}/boxes", params={"frame": 411}).json()) == 1


def test_frame_range_and_whole_video_queries(client, cfr_video):
    for index in (5, 6, 7, 300):
        make_box(client, cfr_video["id"], frame_index=index)
    url = f"/videos/{cfr_video['id']}/boxes"
    in_range = client.get(url, params={"frame_start": 6, "frame_end": 7}).json()
    assert [box["frame_index"] for box in in_range] == [6, 7]
    assert len(client.get(url).json()) == 4
    summary = client.get(f"{url}/summary").json()
    assert summary == [{"frame_index": i, "count": 1} for i in (5, 6, 7, 300)]


def test_update_moves_resizes_and_relabels(client, cfr_video):
    box = make_box(client, cfr_video["id"])
    url = f"/videos/{cfr_video['id']}/boxes"
    updated = client.patch(url, json={"id": box["id"], "x": 200, "y": 100, "width": 50,
                                      "height": 40, "label": "buoy", "version": 1})
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert (body["x"], body["y"], body["width"], body["height"]) == (200, 100, 50, 40)
    assert body["label"] == "buoy" and body["version"] == 2
    assert body["frame_index"] == box["frame_index"]      # an update can never change the frame
    assert client.get(url, params={"frame": box["frame_index"]}).json()[0]["x"] == 200


def test_partial_update_keeps_other_fields(client, cfr_video):
    box = make_box(client, cfr_video["id"])
    body = client.patch(f"/videos/{cfr_video['id']}/boxes", json={"id": box["id"], "label": "person"}).json()
    assert body["label"] == "person"
    assert (body["x"], body["width"]) == (box["x"], box["width"])


def test_stale_version_is_a_409_conflict(client, cfr_video):
    box = make_box(client, cfr_video["id"])
    url = f"/videos/{cfr_video['id']}/boxes"
    assert client.patch(url, json={"id": box["id"], "x": 10, "version": 1}).status_code == 200
    # A second reviewer still holds version 1.
    stale = client.patch(url, json={"id": box["id"], "x": 99, "version": 1})
    assert stale.status_code == 409
    assert "changed by someone else" in stale.json()["detail"]
    assert client.get(url, params={"frame": 10}).json()[0]["x"] == 10     # first write kept


def test_update_cannot_change_the_frame(client, cfr_video):
    box = make_box(client, cfr_video["id"])
    response = client.patch(f"/videos/{cfr_video['id']}/boxes", json={"id": box["id"], "frame_index": 11})
    assert response.status_code == 422


def test_delete_by_query_and_by_body(client, cfr_video):
    url = f"/videos/{cfr_video['id']}/boxes"
    first, second = make_box(client, cfr_video["id"]), make_box(client, cfr_video["id"])
    assert client.delete(url, params={"box_id": first["id"]}).status_code == 204
    assert client.request("DELETE", url, json={"id": second["id"]}).status_code == 204
    assert client.get(url, params={"frame": 10}).json() == []
    assert client.delete(url, params={"box_id": first["id"]}).status_code == 404   # already gone
    assert client.delete(url).status_code == 422                                   # no id at all


def test_box_of_another_video_cannot_be_touched(client, cfr_video, vfr_video):
    box = make_box(client, cfr_video["id"])
    other = f"/videos/{vfr_video['id']}/boxes"
    assert client.patch(other, json={"id": box["id"], "x": 1}).status_code == 404
    assert client.delete(other, params={"box_id": box["id"]}).status_code == 404


def test_invalid_frame_index_is_rejected(client, cfr_video):
    url = f"/videos/{cfr_video['id']}/boxes"
    body = {"frame_index": 450, "label": "boat", "x": 1, "y": 1, "width": 10, "height": 10}
    response = client.post(url, json=body)
    assert response.status_code == 422 and "0..449" in response.json()["detail"]
    assert client.post(url, json={**body, "frame_index": -1}).status_code == 422
    assert client.post("/videos/999999/boxes", json={**body, "frame_index": 0}).status_code == 404


@pytest.mark.parametrize("change", [
    {"x": -1}, {"y": -0.5}, {"width": 0}, {"height": -5}, {"width": 0.5},
    {"x": 600, "width": 100},           # right edge 700 > 640
    {"y": 300, "height": 61},           # bottom edge 361 > 360
    {"label": ""}, {"label": "<script>"}, {"label": "x" * 51},
    {"x": "abc"}, {"unknown_field": 1},
])
def test_invalid_box_is_rejected_with_422(client, cfr_video, change):
    body = {"frame_index": 0, "label": "boat", "x": 10, "y": 10, "width": 50, "height": 50, **change}
    response = client.post(f"/videos/{cfr_video['id']}/boxes", json=body)
    assert response.status_code == 422, response.text
    assert client.get(f"/videos/{cfr_video['id']}/boxes", params={"frame": 0}).json() == []


def test_nan_and_infinity_are_rejected(client, cfr_video):
    for bad in ("NaN", "Infinity"):
        raw = ('{"frame_index": 0, "label": "boat", "x": %s, "y": 1, "width": 5, "height": 5}' % bad)
        response = client.post(f"/videos/{cfr_video['id']}/boxes", content=raw,
                               headers={"content-type": "application/json"})
        assert response.status_code == 422


def test_update_that_pushes_box_outside_frame_is_rejected(client, cfr_video):
    box = make_box(client, cfr_video["id"])
    response = client.patch(f"/videos/{cfr_video['id']}/boxes", json={"id": box["id"], "x": 600})
    assert response.status_code == 422 and "does not fit" in response.json()["detail"]


def test_box_may_touch_the_frame_edges_exactly(client, cfr_video):
    box = make_box(client, cfr_video["id"], x=0, y=0, width=640, height=360)
    assert (box["width"], box["height"]) == (640, 360)


def test_wrong_frame_checksum_is_refused(client, cfr_video):
    url = f"/videos/{cfr_video['id']}"
    checksum_of_other_frame = client.get(f"{url}/frames/21").json()["checksum"]
    body = {"frame_index": 20, "label": "boat", "x": 1, "y": 1, "width": 10, "height": 10}
    refused = client.post(f"{url}/boxes", json={**body, "expected_frame_checksum": checksum_of_other_frame})
    assert refused.status_code == 409 and "Frame identity mismatch" in refused.json()["detail"]
    right = client.get(f"{url}/frames/20").json()["checksum"]
    assert client.post(f"{url}/boxes", json={**body, "expected_frame_checksum": right}).status_code == 201


def test_frame_alias_and_new_label_are_accepted(client, cfr_video):
    response = client.post(f"/videos/{cfr_video['id']}/boxes",
                           json={"frame": 3, "label": "Fishing Trawler", "x": 1, "y": 1, "width": 9, "height": 9})
    assert response.status_code == 201
    assert response.json()["frame_index"] == 3 and response.json()["label"] == "fishing trawler"
    assert "fishing trawler" in [c["name"] for c in client.get("/categories").json()]


def test_database_itself_refuses_a_box_on_a_missing_frame(db, cfr_video):
    """Even if the API had a bug, PostgreSQL's foreign key would stop the row."""
    category_id = db.execute(text("INSERT INTO categories (name) VALUES ('fk-test') "
                                  "ON CONFLICT (name) DO UPDATE SET name = excluded.name "
                                  "RETURNING id")).scalar_one()
    insert = text("INSERT INTO annotations (video_id, frame_index, category_id, x, y, width, height, version) "
                  "VALUES (:video, :frame, :category, 1, 1, 5, 5, 1)")
    with pytest.raises(IntegrityError, match="fk_annotations_frame"):
        db.execute(insert, {"video": cfr_video["id"], "frame": 99999, "category": category_id})
    db.rollback()
    with pytest.raises(IntegrityError, match="ck_annotations_size_positive"):
        db.execute(text("INSERT INTO annotations (video_id, frame_index, category_id, x, y, width, height, version) "
                        "VALUES (:video, 0, :category, 1, 1, 0, 5, 1)"),
                   {"video": cfr_video["id"], "category": category_id})
    db.rollback()


def test_deleting_a_video_removes_its_boxes(client, db):
    video = upload(client, SAMPLE_DATA / "test_vfr.mp4").json()
    make_box(client, video["id"], frame_index=1)
    assert client.delete(f"/videos/{video['id']}").status_code == 204
    remaining = db.execute(text("SELECT count(*) FROM annotations WHERE video_id = :v"),
                           {"v": video["id"]}).scalar_one()
    frames = db.execute(text("SELECT count(*) FROM frames WHERE video_id = :v"),
                        {"v": video["id"]}).scalar_one()
    assert (remaining, frames) == (0, 0)
