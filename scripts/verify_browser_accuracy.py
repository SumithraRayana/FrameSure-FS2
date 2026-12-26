#!/usr/bin/env python3
"""Frame-accuracy proof in a REAL browser, through the real UI.

Needs the app running (docker compose up) plus, on the host:
    pip install -r scripts/requirements-e2e.txt
    python -m playwright install chromium      (or pass --chrome /path/to/chrome)

Part A - "the frame shown is the frame saved" (20 jumps per test clip):
  1. type a random frame number into the Frame box and press Enter;
  2. read the frame counter the UI shows;
  3. read the pixels the viewer painted (canvas) and decode the number drawn on the picture;
  4. draw a box with the mouse, wait for "saved", then ask the API which frame the box is on;
  5. compare the saved coordinates with the image-pixel position the mouse was aimed at;
  6. delete the box again through the UI.
  The browser window is resized and zoomed between jumps on purpose.

Part B - Seek Lab: the same 20 jumps with a plain <video> element and three
time-based seeking formulas, measured in this browser.

Writes reports/frame_accuracy_browser.(json|md) and reports/naive_seek_baseline.(json|md).
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.accuracy_service import DEFAULT_JUMPS, DEFAULT_SEED, pick_jumps  # noqa: E402
from app.video_processing.frame_number_reader import FrameNumberReader  # noqa: E402

CLIPS = {"test_cfr": "30000/1001 fps", "test_vfr": "Variable frame rate"}
# Image-pixel rectangle the script draws on every frame (clear of the burned-in number).
DRAW_RECT = {"x": 300.0, "y": 150.0, "width": 120.0, "height": 100.0}
# Mouse positions are whole screen pixels, so a small rounding error is expected.
COORD_TOLERANCE_IMAGE_PX = 1.0
VIEWPORTS = [(1440, 860), (1100, 700), (1680, 980), (1280, 640)]
READY = '[data-testid=stage][data-frame-status="ready"]'
SAVED = '[data-testid=save-status][data-status="saved"]'


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def stage_box(page: Page) -> dict:
    return page.locator("[data-testid=stage]").bounding_box()


def image_to_screen(page: Page, video: dict, x: float, y: float) -> tuple[float, float]:
    box = stage_box(page)
    return (box["x"] + x / video["width"] * box["width"], box["y"] + y / video["height"] * box["height"])


def jump_and_check(page: Page, api: str, video: dict, reader: FrameNumberReader, jump: int, frame: int) -> dict:
    width, height = VIEWPORTS[jump % len(VIEWPORTS)]
    page.set_viewport_size({"width": width, "height": height})
    # Zoom in on every third jump so the picture is scrolled and scaled differently.
    zoom_steps = 2 if jump % 3 == 2 else 0
    page.keyboard.press("0")
    for _ in range(zoom_steps):
        page.keyboard.press("+")

    page.fill("[data-testid=frame-jump]", str(frame))
    page.press("[data-testid=frame-jump]", "Enter")
    page.wait_for_selector(f'[data-testid=stage][data-frame-index="{frame}"][data-frame-status="ready"]')

    ui_frame = int(page.inner_text("[data-testid=hud-frame]"))
    shown_checksum = page.get_attribute("[data-testid=stage]", "data-frame-checksum")
    painted_png = base64.b64decode(page.evaluate(
        "() => document.querySelector('[data-testid=frame-canvas]').toDataURL('image/png').split(',')[1]"))
    reading = reader.read_bytes(painted_png)

    # Draw a box with the mouse on the picture that is on screen right now.
    page.locator("[data-testid=stage]").scroll_into_view_if_needed()
    x0, y0 = image_to_screen(page, video, DRAW_RECT["x"], DRAW_RECT["y"])
    x1, y1 = image_to_screen(page, video, DRAW_RECT["x"] + DRAW_RECT["width"], DRAW_RECT["y"] + DRAW_RECT["height"])
    before = {box["id"] for box in get_json(f"{api}/videos/{video['id']}/boxes?frame={frame}")}
    page.mouse.move(x0, y0)
    page.mouse.down()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2)
    page.mouse.move(x1, y1)
    page.mouse.up()
    page.wait_for_function("() => document.querySelector('[data-testid=box-count]').textContent !== '…'")
    page.wait_for_selector(SAVED)
    page.wait_for_function(
        "async ([url, known]) => (await (await fetch(url)).json()).some((box) => !known.includes(box.id))",
        arg=[f"/api/videos/{video['id']}/boxes?frame={frame}", sorted(before)])

    on_frame = [box for box in get_json(f"{api}/videos/{video['id']}/boxes?frame={frame}") if box["id"] not in before]
    neighbours = []
    for other in (frame - 1, frame + 1):
        if 0 <= other < video["frame_count"]:
            neighbours += [box for box in get_json(f"{api}/videos/{video['id']}/boxes?frame={other}")
                           if box["label"] == "boat" and abs(box["x"] - DRAW_RECT["x"]) < 5]
    saved = on_frame[0] if len(on_frame) == 1 else None
    coord_error = None
    if saved:
        coord_error = max(abs(saved[key] - DRAW_RECT[key]) for key in DRAW_RECT)

    # Clean up through the UI: the new box is still selected.
    page.keyboard.press("Delete")
    page.wait_for_function(
        "async ([url, known]) => (await (await fetch(url)).json()).every((box) => known.includes(box.id))",
        arg=[f"/api/videos/{video['id']}/boxes?frame={frame}", sorted(before)])
    page.wait_for_selector(SAVED)

    correct = (ui_frame == frame and reading.number == frame and saved is not None
               and saved["frame_index"] == frame and saved["frame_checksum"] == shown_checksum
               and not neighbours and coord_error is not None and coord_error <= COORD_TOLERANCE_IMAGE_PX)
    return {
        "jump": jump + 1, "requested_frame": frame, "ui_frame_counter": ui_frame,
        "number_on_painted_picture": reading.number, "reader_score": round(reading.min_score, 4),
        "box_saved_on_frame": saved["frame_index"] if saved else None,
        "box_checksum_matches_shown_frame": bool(saved and saved["frame_checksum"] == shown_checksum),
        "box_leaked_to_neighbour_frames": len(neighbours),
        "max_coordinate_error_image_px": None if coord_error is None else round(coord_error, 3),
        "viewport": f"{width}x{height}", "zoom_steps": zoom_steps,
        "error_frames": None if reading.number is None else reading.number - frame,
        "correct": correct,
    }


def summarize(rows: list[dict]) -> dict:
    def distance(row: dict):
        if row["correct"]:
            return 0
        candidates = [value for value in (row["number_on_painted_picture"], row["box_saved_on_frame"], row["ui_frame_counter"])
                      if value is not None and value != row["requested_frame"]]
        return max((abs(value - row["requested_frame"]) for value in candidates), default=None)

    distances = [distance(row) for row in rows]
    return {
        "jumps_tested": len(rows),
        "correct_frame": sum(1 for d in distances if d == 0),
        "off_by_one": sum(1 for d in distances if d == 1),
        "off_by_more": sum(1 for d in distances if d is None or d > 1),
        "max_coordinate_error_image_px": max((row["max_coordinate_error_image_px"] or 0) for row in rows),
        "misses": [row for row in rows if not row["correct"]],
    }


def run_seek_lab(page: Page, web: str, video: dict, seed: int) -> dict:
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(f"{web}/videos/{video['id']}/seek-lab")
    page.wait_for_selector("[data-testid=seek-lab-run]")
    page.fill("#lab-seed", str(seed))
    page.click("[data-testid=seek-lab-run]")
    page.wait_for_selector('[data-testid=seek-lab-table][data-state="done"]', timeout=180_000)
    return json.loads(page.inner_text("[data-testid=seek-lab-json]", timeout=5000) or
                      page.evaluate("() => document.querySelector('[data-testid=seek-lab-json]').textContent"))


def browser_markdown(report: dict) -> str:
    lines = ["# Frame accuracy: real browser, through the UI", "",
             f"Generated {report['generated_at']} by `scripts/verify_browser_accuracy.py` (seed {report['seed']}).", "",
             f"Browser: {report['browser']}.", "",
             "| Clip | Jumps tested | Correct frame | Off by one | Off by more |", "|---|---:|---:|---:|---:|"]
    for clip in report["clips"]:
        s = clip["summary"]
        lines.append(f"| {clip['clip']} | {s['jumps_tested']} | {s['correct_frame']} | {s['off_by_one']} | {s['off_by_more']} |")
    lines += ["", "Correct means all of: the UI counter shows the requested frame, the picture painted in the viewer carries "
              "that number, a box drawn with the mouse is stored on that frame (and on no neighbour) with the checksum of "
              f"the shown picture, and its stored coordinates are within {COORD_TOLERANCE_IMAGE_PX} image pixel of the target.", ""]
    for clip in report["clips"]:
        lines += [f"## {clip['clip']}", "",
                  f"Largest coordinate error across window sizes and zoom levels: "
                  f"**{clip['summary']['max_coordinate_error_image_px']} image px**. Misses: **{len(clip['summary']['misses'])}**.", "",
                  "| # | Requested | UI counter | On picture | Box saved on | Coord. error (px) | Window | Zoom steps | Result |",
                  "|---:|---:|---:|---:|---:|---:|---|---:|---|"]
        for row in clip["jumps"]:
            lines.append(f"| {row['jump']} | {row['requested_frame']} | {row['ui_frame_counter']} | {row['number_on_painted_picture']} | "
                         f"{row['box_saved_on_frame']} | {row['max_coordinate_error_image_px']} | {row['viewport']} | {row['zoom_steps']} | "
                         f"{'correct' if row['correct'] else 'MISS'} |")
        lines.append("")
    return "\n".join(lines)


def seek_markdown(report: dict) -> str:
    lines = ["# Baseline: time-based seeking with a `<video>` element", "",
             f"Generated {report['generated_at']} by `scripts/verify_browser_accuracy.py` in {report['browser']}.", "",
             "Same 20 seeded jumps per clip. After each seek the displayed video frame is captured and the number drawn "
             "on it is read. The last row is FrameSure's own path (frame image requested by index).", ""]
    for clip in report["clips"]:
        lab = clip["seek_lab"]
        total = len(lab["jumps"])
        lines += [f"## {clip['clip']}", "", "| Method | Formula | Correct frame | Off by one | Off by more |", "|---|---|---:|---:|---:|"]
        for name, result in lab["strategies"].items():
            lines.append(f"| `<video>` {name} | `{result['formula']}` | {result['correct']} / {total} | {result['offByOne']} | {result['offByMore']} |")
        own = lab["indexed_frames"]
        lines += [f"| FrameSure indexed frame | `GET /videos/{{id}}/frames/n/image` | {own['correct']} / {total} | {own['offByOne']} | {own['offByMore']} |", "",
                  "| Requested | " + " | ".join(lab["strategies"]) + " | indexed |", "|---:|" + "---:|" * (len(lab["strategies"]) + 1)]
        for row in lab["jumps"]:
            lines.append(f"| {row['requested']} | " + " | ".join(str(row["shown"].get(name)) for name in lab["strategies"]) + f" | {row['indexed']} |")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--web", default="http://localhost:3000", help="URL of the FrameSure website")
    parser.add_argument("--api", default="http://localhost:8000", help="URL of the FrameSure API")
    parser.add_argument("--chrome", default=None, help="Path to a Chrome/Chromium binary (default: Playwright's)")
    parser.add_argument("--jumps", type=int, default=DEFAULT_JUMPS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "reports")
    args = parser.parse_args()

    videos = {video["kind"]: video for video in get_json(f"{args.api}/videos") if video["kind"] in CLIPS}
    if set(videos) != set(CLIPS):
        print("Both test clips must be loaded (did the demo seed run?)", file=sys.stderr)
        return 2
    reader = FrameNumberReader(REPO_ROOT / "sample_data")
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chrome, args=["--no-sandbox"])
        page = browser.new_page()
        browser_name = f"{browser.browser_type.name} {browser.version} (headless), {page.evaluate('navigator.userAgent')}"
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))

        ui_report = {"generated_at": generated_at, "seed": args.seed, "browser": browser_name, "clips": []}
        seek_report = {"generated_at": generated_at, "seed": args.seed, "browser": browser_name, "clips": []}
        for kind, label in CLIPS.items():
            video = videos[kind]
            page.goto(f"{args.web}/videos/{video['id']}")
            page.wait_for_selector(READY)
            page.click("[data-testid=label-boat]")
            rows = [jump_and_check(page, args.api, video, reader, jump, frame)
                    for jump, frame in enumerate(pick_jumps(video["frame_count"], args.jumps, args.seed))]
            ui_report["clips"].append({"clip": label, "video_id": video["id"], "summary": summarize(rows), "jumps": rows})
            seek_report["clips"].append({"clip": label, "video_id": video["id"],
                                         "seek_lab": run_seek_lab(page, args.web, video, args.seed)})
        ui_report["page_errors"] = page_errors
        browser.close()

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "frame_accuracy_browser.json").write_text(json.dumps(ui_report, indent=2) + "\n")
    (args.out / "frame_accuracy_browser.md").write_text(browser_markdown(ui_report) + "\n")
    (args.out / "naive_seek_baseline.json").write_text(json.dumps(seek_report, indent=2) + "\n")
    (args.out / "naive_seek_baseline.md").write_text(seek_markdown(seek_report) + "\n")

    failed = 0
    for clip in ui_report["clips"]:
        s = clip["summary"]
        failed += s["off_by_one"] + s["off_by_more"]
        print(f"UI    {clip['clip']:<22} correct={s['correct_frame']}/{s['jumps_tested']} off_by_one={s['off_by_one']} "
              f"off_by_more={s['off_by_more']} max_coord_error={s['max_coordinate_error_image_px']}px")
        for miss in s["misses"]:
            print("   MISS:", json.dumps(miss))
    for clip in seek_report["clips"]:
        lab = clip["seek_lab"]
        parts = [f"{name}: {result['correct']}/{len(lab['jumps'])}" for name, result in lab["strategies"].items()]
        print(f"VIDEO {clip['clip']:<22} " + ", ".join(parts) + f" | indexed: {lab['indexed_frames']['correct']}/{len(lab['jumps'])}")
    if page_errors:
        print("Page errors:", page_errors[:5])
    return 1 if failed or page_errors else 0


if __name__ == "__main__":
    sys.exit(main())
