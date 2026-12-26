"""The frame-accuracy proof at API level.

20 seeded random jumps per clip, exactly as the assignment asks. For every
jump three independent things must agree with the requested index:
  1. the index reported by the server (X-Frame-Index),
  2. the SHA-256 of the returned bytes vs. the checksum stored at extraction,
  3. the number physically drawn on the picture (template-matching reader).
"""
import pytest

from app.api.diagnostics import get_reader
from app.services import accuracy_service
from app.services.accuracy_service import FetchedFrame


def http_fetcher(client, video_id: int, offset: int = 0):
    """Fetch through the public HTTP endpoint, the same one the player uses."""
    def fetch(frame_index: int) -> FetchedFrame:
        response = client.get(f"/videos/{video_id}/frames/{frame_index + offset}/image")
        assert response.status_code == 200, response.text
        headers = response.headers
        return FetchedFrame(
            reported_index=int(headers["x-frame-index"]) - offset,
            reported_checksum=headers["x-frame-checksum"], pts=int(headers["x-frame-pts"]),
            timestamp_seconds=float(headers["x-frame-timestamp"]), image_bytes=response.content)
    return fetch


@pytest.mark.parametrize("fixture_name", ["cfr_video", "vfr_video"])
def test_twenty_random_jumps_land_on_the_requested_frame(client, request, fixture_name):
    video = request.getfixturevalue(fixture_name)
    jumps = accuracy_service.pick_jumps(video["frame_count"], 20, accuracy_service.DEFAULT_SEED)
    assert len(jumps) == 20 and len(set(jumps)) == 20
    assert 0 in jumps and video["frame_count"] - 1 in jumps

    results = accuracy_service.run_jumps(jumps, http_fetcher(client, video["id"]), get_reader())
    summary = accuracy_service.summarize(results)
    assert summary == {"jumps_tested": 20, "correct_frame": 20, "off_by_one": 0,
                       "off_by_more": 0, "misses": []}, summary["misses"]
    assert all(r.burned_in_number == r.requested_frame for r in results)


def test_harness_detects_an_off_by_one_server(client, cfr_video):
    """Negative control: if the server returned frame N+1, the test MUST notice.

    Without this, a green accuracy test could just mean the checker is blind.
    """
    jumps = [5, 100, 448]
    shifted = http_fetcher(client, cfr_video["id"], offset=1)   # deliberately wrong picture
    summary = accuracy_service.summarize(accuracy_service.run_jumps(jumps, shifted, get_reader()))
    assert summary["correct_frame"] == 0 and summary["off_by_one"] == 3
    assert [miss["error_frames"] for miss in summary["misses"]] == [1, 1, 1]


@pytest.mark.parametrize("fixture_name", ["cfr_video", "vfr_video"])
def test_every_single_frame_shows_its_own_number(client, request, fixture_name):
    """Exhaustive version of the jump test: all frames, not a sample."""
    video = request.getfixturevalue(fixture_name)
    reader = get_reader()
    wrong = []
    for index in range(video["frame_count"]):
        image = client.get(f"/videos/{video['id']}/frames/{index}/image").content
        if reader.read_bytes(image).number != index:
            wrong.append(index)
    assert wrong == []


def test_accuracy_check_endpoint_reports_per_jump_results(client, vfr_video):
    body = client.post(f"/videos/{vfr_video['id']}/accuracy-check?jumps=20&seed=7").json()
    assert body["summary"]["jumps_tested"] == 20
    assert len(body["results"]) == 20
    # An uploaded clip has kind 'upload', so only index + checksum are checked there.
    assert body["burned_in_numbers_checked"] is False
    assert body["summary"]["correct_frame"] == 20


def test_reader_refuses_to_guess_on_pictures_without_a_number(client, tmp_path):
    import cv2
    import numpy as np
    noise = np.random.default_rng(0).integers(0, 255, (360, 640), dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", noise)
    assert ok and get_reader().read_bytes(encoded.tobytes()).number is None
