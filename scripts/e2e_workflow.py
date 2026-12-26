#!/usr/bin/env python3
"""End-to-end workflow check in a real browser: upload -> annotate -> reload -> export.

Needs the app running and the same host setup as verify_browser_accuracy.py.
Each step is recorded in reports/e2e_workflow.md; the script exits non-zero
if any step fails.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE = REPO_ROOT / "sample_data" / "test_vfr.mp4"
FRAME = 137
RECT = {"x": 200.0, "y": 120.0, "width": 160.0, "height": 90.0}
SAVED = '[data-testid=save-status][data-status="saved"]'
steps: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    steps.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def to_screen(page: Page, x: float, y: float) -> tuple[float, float]:
    box = page.locator("[data-testid=stage]").bounding_box()
    return box["x"] + x / 640 * box["width"], box["y"] + y / 360 * box["height"]


def drag(page: Page, start: tuple[float, float], end: tuple[float, float]) -> None:
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    page.mouse.move(*end)
    page.mouse.up()


def go_to_frame(page: Page, frame: int) -> None:
    page.fill("[data-testid=frame-jump]", str(frame))
    page.press("[data-testid=frame-jump]", "Enter")
    page.wait_for_selector(f'[data-testid=stage][data-frame-index="{frame}"][data-frame-status="ready"]')
    page.wait_for_function("() => document.querySelector('[data-testid=box-count]').textContent !== '…'")


def wait_for_boxes(page: Page, video_id: int, frame: int, predicate_js: str) -> None:
    """Poll the API from inside the page until `predicate_js(boxes)` is true."""
    page.wait_for_function(
        f"async (url) => ({predicate_js})(await (await fetch(url)).json())",
        arg=f"/api/videos/{video_id}/boxes?frame={frame}")
    page.wait_for_selector(SAVED)


def run(page: Page, web: str, api: str) -> None:
    # 1. fresh start shows the seeded clips with their demo boxes
    page.goto(web)
    page.wait_for_selector("[data-testid=video-row-demo]")
    seeded = {video["kind"]: video for video in get_json(f"{api}/videos") if video["kind"] != "upload"}
    record("Library lists both test clips and the demo clip with saved boxes",
           set(seeded) == {"test_cfr", "test_vfr", "demo"} and all(video["box_count"] > 0 for video in seeded.values()),
           ", ".join(f"{kind}: {video['frame_count']} frames, {video['box_count']} boxes" for kind, video in sorted(seeded.items())))

    # 2. bad input: wrong type (caught in the browser) and a fake video (caught by ffprobe on the server)
    with tempfile.TemporaryDirectory() as temp:
        notes = Path(temp) / "notes.txt"
        notes.write_text("not a video")
        page.set_input_files("[data-testid=upload-input]", str(notes))
        message = page.inner_text("[data-testid=upload-error]")
        record("Uploading a .txt file shows a clear error", "not a supported video" in message, message.strip())

        fake = Path(temp) / "fake.mp4"
        fake.write_bytes(b"this is not an mp4 " * 400)
        page.set_input_files("[data-testid=upload-input]", str(fake))
        page.wait_for_function("() => document.querySelector('[data-testid=upload-error]')?.textContent.includes('could not be read')")
        message = page.inner_text("[data-testid=upload-error]")
        record("Uploading garbage named .mp4 shows the server's error", "could not be read as a video" in message, message.strip())

    # 3. normal input: upload a real clip
    page.set_input_files("[data-testid=upload-input]", str(SAMPLE))
    page.wait_for_url("**/videos/*", timeout=120_000)
    video_id = int(page.url.rstrip("/").split("/")[-1])
    page.wait_for_selector('[data-testid=stage][data-frame-status="ready"]')
    video = get_json(f"{api}/videos/{video_id}")
    record("Upload opens the workspace with the right frame count", video["frame_count"] == 249 and video["kind"] == "upload",
           f"video {video_id}, {video['frame_count']} frames, {video['frame_rate_mode']}")

    # 4. annotate a frame
    go_to_frame(page, FRAME)
    page.click("[data-testid=label-ship]")
    drag(page, to_screen(page, RECT["x"], RECT["y"]), to_screen(page, RECT["x"] + RECT["width"], RECT["y"] + RECT["height"]))
    wait_for_boxes(page, video_id, FRAME, "(boxes) => boxes.length === 1")
    saved = get_json(f"{api}/videos/{video_id}/boxes?frame={FRAME}")[0]
    error = max(abs(saved[key] - RECT[key]) for key in RECT)
    record("A drawn box is saved on the displayed frame with the chosen label",
           saved["frame_index"] == FRAME and saved["label"] == "ship" and error <= 1.0,
           f"frame {saved['frame_index']}, label {saved['label']}, coordinate error {error:.2f} px")

    # 5. reload the page: the box comes back, and stays put when the window changes size
    page.reload()
    page.wait_for_selector('[data-testid=stage][data-frame-status="ready"]')
    go_to_frame(page, FRAME)
    reloaded = page.inner_text("[data-testid=box-count]") == "1"
    worst = 0.0
    for width, height in [(1440, 860), (1000, 620), (1700, 1000)]:
        page.set_viewport_size({"width": width, "height": height})
        page.wait_for_timeout(250)
        on_screen = page.locator("[data-box-key] rect").first.bounding_box()
        expected_left, expected_top = to_screen(page, saved["x"], saved["y"])
        expected_right, expected_bottom = to_screen(page, saved["x"] + saved["width"], saved["y"] + saved["height"])
        worst = max(worst, abs(on_screen["x"] - expected_left), abs(on_screen["y"] - expected_top),
                    abs(on_screen["x"] + on_screen["width"] - expected_right),
                    abs(on_screen["y"] + on_screen["height"] - expected_bottom))
    # The stroke is centred on the box edge, so the painted rectangle is up to ~1.5 px larger per side.
    record("After reload the box is still there and tracks the picture at three window sizes", reloaded and worst <= 2.5,
           f"worst edge offset {worst:.2f} screen px (includes half the outline width)")
    page.set_viewport_size({"width": 1440, "height": 860})
    page.wait_for_timeout(250)

    # 6. move, undo, redo
    centre = to_screen(page, saved["x"] + saved["width"] / 2, saved["y"] + saved["height"] / 2)
    drag(page, centre, (centre[0] + 80, centre[1] + 40))
    wait_for_boxes(page, video_id, FRAME, f"(boxes) => boxes[0].x !== {saved['x']}")
    moved = get_json(f"{api}/videos/{video_id}/boxes?frame={FRAME}")[0]
    page.keyboard.press("Control+z")
    wait_for_boxes(page, video_id, FRAME, f"(boxes) => boxes[0].x === {saved['x']}")
    undone = get_json(f"{api}/videos/{video_id}/boxes?frame={FRAME}")[0]
    page.keyboard.press("Control+Shift+z")
    wait_for_boxes(page, video_id, FRAME, f"(boxes) => boxes[0].x === {moved['x']}")
    record("Move, undo (Ctrl+Z) and redo (Ctrl+Shift+Z) are all persisted",
           moved["x"] > saved["x"] and (undone["x"], undone["y"]) == (saved["x"], saved["y"]),
           f"x: {saved['x']} -> {moved['x']} -> {undone['x']} -> {moved['x']}")

    # 7. keyboard navigation and playback
    page.keyboard.press("Escape")
    page.keyboard.press("d")
    page.wait_for_selector(f'[data-testid=stage][data-frame-index="{FRAME + 1}"]')
    page.keyboard.press("a")
    page.wait_for_selector(f'[data-testid=stage][data-frame-index="{FRAME}"]')
    # Start with a MOUSE click on the play button, stop with the keyboard: the
    # clicked button must not swallow or double-handle the Space key.
    page.click("[data-testid=play-toggle]")
    page.wait_for_function(f"() => Number(document.querySelector('[data-testid=stage]').dataset.frameIndex) >= {FRAME + 5}")
    page.keyboard.press("Space")
    page.wait_for_timeout(400)
    stopped_at = int(page.get_attribute("[data-testid=stage]", "data-frame-index"))
    page.wait_for_timeout(500)
    still_at = int(page.get_attribute("[data-testid=stage]", "data-frame-index"))
    record("Keyboard: D / A step one frame; play by click, pause by Space", stopped_at == still_at and stopped_at >= FRAME + 5,
           f"stepped {FRAME}->{FRAME + 1}->{FRAME}, played to {stopped_at} and stayed there")

    # 8. export through the UI and compare with what the API holds
    with page.expect_download() as download_info:
        page.click("[data-testid=export]")
    exported = json.loads(Path(download_info.value.path()).read_text())
    stored = get_json(f"{api}/videos/{video_id}/boxes")
    by_id = {annotation["id"]: annotation for annotation in exported["annotations"]}
    images = {image["id"]: image for image in exported["images"]}
    same = len(by_id) == len(stored) == 1 and all(
        by_id[box["id"]]["bbox"] == [box["x"], box["y"], box["width"], box["height"]]
        and images[by_id[box["id"]]["image_id"]]["frame_index"] == box["frame_index"] for box in stored)
    record("The downloaded COCO file equals the saved boxes", same,
           f"{download_info.value.suggested_filename}: {len(exported['annotations'])} annotation(s), "
           f"bbox {exported['annotations'][0]['bbox']} on frame {exported['images'][0]['frame_index']}")

    # 9. delete the box with the keyboard
    go_to_frame(page, FRAME)
    page.mouse.click(*to_screen(page, moved["x"] + moved["width"] / 2, moved["y"] + moved["height"] / 2))
    page.keyboard.press("Delete")
    wait_for_boxes(page, video_id, FRAME, "(boxes) => boxes.length === 0")
    record("Delete key removes the selected box from the database", get_json(f"{api}/videos/{video_id}/boxes") == [])

    # 10. delete the uploaded video from the library
    page.goto(web)
    page.wait_for_selector("[data-testid=video-row-upload]")
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("[data-testid=video-row-upload] button[title='Delete video']").first.click()
    page.wait_for_function(
        "async (url) => (await fetch(url)).status === 404", arg=f"/api/videos/{video_id}")
    record("Deleting the uploaded video removes it", True, f"GET /videos/{video_id} -> 404")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--web", default="http://localhost:3000")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--chrome", default=None)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "reports")
    args = parser.parse_args()

    page_errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chrome, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 860}, accept_downloads=True)
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        version = browser.version
        try:
            run(page, args.web, args.api)
        except Exception as error:      # a step that cannot even run is a failed step, with its reason
            record("Workflow aborted", False, f"{type(error).__name__}: {str(error).splitlines()[0]}")
        browser.close()
    record("No uncaught JavaScript errors during the run", not page_errors, "; ".join(page_errors[:3]))

    lines = ["# End-to-end workflow check", "",
             f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} by `scripts/e2e_workflow.py` "
             f"in headless Chromium {version}.", "", "| # | Step | Result | Detail |", "|---:|---|---|---|"]
    lines += [f"| {number} | {name} | {'PASS' if ok else '**FAIL**'} | {detail} |" for number, (name, ok, detail) in enumerate(steps, 1)]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "e2e_workflow.md").write_text("\n".join(lines) + "\n")
    return 0 if all(ok for _, ok, _ in steps) else 1


if __name__ == "__main__":
    sys.exit(main())
