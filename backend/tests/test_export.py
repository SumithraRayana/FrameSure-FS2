"""COCO export: structure, id mapping, and equality with what is stored."""
from sqlalchemy import text

from tests.conftest import make_box


def _seed_boxes(client, video_id):
    return [
        make_box(client, video_id, frame_index=0, label="boat", x=10.5, y=20.25, width=100, height=50),
        make_box(client, video_id, frame_index=0, label="buoy", x=300, y=200, width=30.75, height=40),
        make_box(client, video_id, frame_index=137, label="boat", x=0, y=0, width=640, height=360),
        make_box(client, video_id, frame_index=248, label="person", x=5, y=5, width=12.5, height=30),
    ]


def test_export_is_a_downloadable_coco_document(client, vfr_video):
    _seed_boxes(client, vfr_video["id"])
    response = client.get(f"/videos/{vfr_video['id']}/export")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="test_vfr_coco.json"'
    assert response.headers["x-annotation-count"] == "4"
    coco = response.json()
    assert set(coco) == {"info", "licenses", "images", "annotations", "categories"}
    for image in coco["images"]:
        assert {"id", "file_name", "width", "height"} <= set(image)
    for annotation in coco["annotations"]:
        assert {"id", "image_id", "category_id", "bbox", "area", "iscrowd"} <= set(annotation)
        assert annotation["iscrowd"] == 0 and len(annotation["bbox"]) == 4


def test_exported_boxes_equal_saved_boxes(client, db, vfr_video):
    """The assignment's required test: exported boxes match the saved ones."""
    _seed_boxes(client, vfr_video["id"])
    coco = client.get(f"/videos/{vfr_video['id']}/export").json()
    rows = db.execute(text(
        "SELECT a.id, a.frame_index, a.x, a.y, a.width, a.height, a.category_id, c.name, f.id AS frame_id "
        "FROM annotations a JOIN categories c ON c.id = a.category_id "
        "JOIN frames f ON f.video_id = a.video_id AND f.frame_index = a.frame_index "
        "WHERE a.video_id = :v ORDER BY a.id"), {"v": vfr_video["id"]}).mappings().all()
    assert len(rows) == len(coco["annotations"]) == 4

    images = {image["id"]: image for image in coco["images"]}
    categories = {category["id"]: category["name"] for category in coco["categories"]}
    exported = {annotation["id"]: annotation for annotation in coco["annotations"]}
    for row in rows:
        annotation = exported[row["id"]]
        assert annotation["bbox"] == [row["x"], row["y"], row["width"], row["height"]]   # bit-exact
        assert annotation["area"] == row["width"] * row["height"]
        assert annotation["image_id"] == row["frame_id"]
        assert images[annotation["image_id"]]["frame_index"] == row["frame_index"]       # right frame
        assert categories[annotation["category_id"]] == row["name"]                      # right label


def test_image_entries_carry_the_exact_frame_identity(client, vfr_video):
    _seed_boxes(client, vfr_video["id"])
    coco = client.get(f"/videos/{vfr_video['id']}/export").json()
    assert [image["frame_index"] for image in coco["images"]] == [0, 137, 248]
    for image in coco["images"]:
        frame = client.get(f"/videos/{vfr_video['id']}/frames/{image['frame_index']}").json()
        assert image["pts"] == frame["pts"] and image["sha256"] == frame["checksum"]
        assert image["file_name"] == f"test_vfr/frame_{image['frame_index']:06d}.jpg"
        assert (image["width"], image["height"]) == (640, 360)


def test_all_references_resolve_and_boxes_stay_inside_images(client, vfr_video):
    _seed_boxes(client, vfr_video["id"])
    coco = client.get(f"/videos/{vfr_video['id']}/export").json()
    images = {image["id"]: image for image in coco["images"]}
    category_ids = {category["id"] for category in coco["categories"]}
    assert len({a["id"] for a in coco["annotations"]}) == len(coco["annotations"])
    for annotation in coco["annotations"]:
        image = images[annotation["image_id"]]
        x, y, width, height = annotation["bbox"]
        assert annotation["category_id"] in category_ids
        assert x >= 0 and y >= 0 and x + width <= image["width"] and y + height <= image["height"]


def test_unannotated_frames_are_only_listed_on_request(client, vfr_video):
    make_box(client, vfr_video["id"], frame_index=4)
    url = f"/videos/{vfr_video['id']}/export"
    assert len(client.get(url).json()["images"]) == 1
    everything = client.get(url, params={"include_empty_frames": True}).json()
    assert len(everything["images"]) == vfr_video["frame_count"]
    assert len(everything["annotations"]) == 1


def test_export_reflects_updates_and_deletes(client, vfr_video):
    boxes = _seed_boxes(client, vfr_video["id"])
    url = f"/videos/{vfr_video['id']}"
    client.patch(f"{url}/boxes", json={"id": boxes[0]["id"], "x": 77.5})
    client.delete(f"{url}/boxes", params={"box_id": boxes[1]["id"]})
    coco = client.get(f"{url}/export").json()
    by_id = {a["id"]: a for a in coco["annotations"]}
    assert boxes[1]["id"] not in by_id and by_id[boxes[0]["id"]]["bbox"][0] == 77.5


def test_export_of_video_without_boxes_is_valid_and_empty(client, cfr_video):
    coco = client.get(f"/videos/{cfr_video['id']}/export").json()
    assert coco["images"] == [] and coco["annotations"] == [] and len(coco["categories"]) >= 0
