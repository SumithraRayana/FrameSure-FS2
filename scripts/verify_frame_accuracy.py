#!/usr/bin/env python3
"""Frame-accuracy proof against a RUNNING FrameSure API.

For each of the two test clips it makes 20 seeded random jumps through the
public HTTP endpoint the player uses (GET /videos/{id}/frames/{n}/image) and
checks every jump three ways:

  1. X-Frame-Index header == requested index
  2. SHA-256 of the received bytes == checksum stored when the frame was extracted
  3. the number DRAWN ON THE PICTURE (read by template matching) == requested index

It also cross-checks each frame's timestamp against an independent ffprobe
run on the original clip, and computes what an ideal time-based seek
(`t = n / average_fps`) would have shown instead: the "naive baseline".

Run inside the stack (no host Python needed):

    docker compose exec api python /srv/scripts/verify_frame_accuracy.py

Writes reports/frame_accuracy_api.json and reports/frame_accuracy_api.md.
"""
from __future__ import annotations

import argparse
import bisect
import json
import platform
import subprocess
import sys
import urllib.request
from dataclasses import asdict
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services import accuracy_service  # noqa: E402
from app.services.accuracy_service import FetchedFrame  # noqa: E402
from app.video_processing.frame_number_reader import FrameNumberReader  # noqa: E402
from app.video_processing.probe import probe_frame_pts  # noqa: E402

SAMPLE_DATA = REPO_ROOT / "sample_data"
CLIPS = {"test_cfr": ("30000/1001 fps", "test_cfr_30000_1001.mp4"),
         "test_vfr": ("Variable frame rate", "test_vfr.mp4")}


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def machine_description() -> dict:
    def first_line(cmd: list[str]) -> str:
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.splitlines()[0]
        except (OSError, IndexError, subprocess.TimeoutExpired):
            return "unknown"

    cpu, memory_gb = "unknown", None
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal"):
                memory_gb = round(int(line.split()[1]) / 1024 / 1024, 1)
    except OSError:
        pass
    import os
    return {"os": platform.platform(), "cpu": cpu, "cpu_count": os.cpu_count(), "memory_gb": memory_gb,
            "python": platform.python_version(), "ffmpeg": first_line(["ffmpeg", "-version"])}


def naive_seek_frame(timestamps: list[float], frame_index: int, average_fps: float) -> int:
    """Frame an IDEAL player shows at t = n / average_fps: the last frame whose timestamp <= t.

    This is arithmetic on the real timestamps, not a browser measurement. Real
    browsers can only be worse (see reports/naive_seek_baseline.json for those).
    """
    target_time = frame_index / average_fps
    return max(bisect.bisect_right(timestamps, target_time) - 1, 0)


def check_clip(api: str, video: dict, reader: FrameNumberReader, jumps: int, seed: int) -> dict:
    video_id = video["id"]
    label, file_name = CLIPS[video["kind"]]
    manifest = get_json(f"{api}/videos/{video_id}/frames")

    def fetch(frame_index: int) -> FetchedFrame:
        with urllib.request.urlopen(f"{api}/videos/{video_id}/frames/{frame_index}/image", timeout=30) as response:
            headers = response.headers
            return FetchedFrame(
                reported_index=int(headers["X-Frame-Index"]), reported_checksum=headers["X-Frame-Checksum"],
                pts=int(headers["X-Frame-Pts"]), timestamp_seconds=float(headers["X-Frame-Timestamp"]),
                image_bytes=response.read())

    requested = accuracy_service.pick_jumps(video["frame_count"], jumps, seed)
    results = accuracy_service.run_jumps(requested, fetch, reader)
    summary = accuracy_service.summarize(results)

    # Independent timestamp check: ffprobe on the committed source clip.
    ffprobe_pts = probe_frame_pts(SAMPLE_DATA / file_name)
    time_base = Fraction(manifest["time_base"])
    pts_mismatches = [r.requested_frame for r in results if ffprobe_pts[r.requested_frame] != r.pts]
    manifest_matches_ffprobe = manifest["pts"] == ffprobe_pts

    naive = []
    for result in results:
        shown = naive_seek_frame(manifest["timestamps"], result.requested_frame, video["average_fps"])
        naive.append({"requested_frame": result.requested_frame, "frame_shown": shown,
                      "error_frames": shown - result.requested_frame})
    naive_summary = {
        "formula": "t = n / average_fps, ideal seek shows the last frame with timestamp <= t",
        "correct_frame": sum(1 for row in naive if row["error_frames"] == 0),
        "off_by_one": sum(1 for row in naive if abs(row["error_frames"]) == 1),
        "off_by_more": sum(1 for row in naive if abs(row["error_frames"]) > 1),
        "jumps": naive,
    }
    return {
        "clip": label, "file": file_name, "video_id": video_id, "frame_count": video["frame_count"],
        "frame_rate_mode": video["frame_rate_mode"], "nominal_fps": video["nominal_fps"],
        "average_fps": video["average_fps"], "time_base": str(time_base),
        "min_frame_gap_ms": video["min_frame_gap_ms"], "max_frame_gap_ms": video["max_frame_gap_ms"],
        "summary": summary,
        "manifest_equals_ffprobe_pts": manifest_matches_ffprobe,
        "jump_pts_mismatches_vs_ffprobe": pts_mismatches,
        "jumps": [asdict(result) for result in results],
        "naive_time_seek_simulation": naive_summary,
    }


def to_markdown(report: dict) -> str:
    lines = [
        "# Frame accuracy: API level", "",
        f"Generated {report['generated_at']} by `scripts/verify_frame_accuracy.py` (seed {report['seed']}).", "",
        f"Machine: {report['machine']['cpu']} ({report['machine']['cpu_count']} logical CPUs, "
        f"{report['machine']['memory_gb']} GB RAM), {report['machine']['os']}, {report['machine']['ffmpeg']}.", "",
        "| Clip | Jumps tested | Correct frame | Off by one | Off by more |", "|---|---:|---:|---:|---:|",
    ]
    for clip in report["clips"]:
        s = clip["summary"]
        lines.append(f"| {clip['clip']} | {s['jumps_tested']} | {s['correct_frame']} | {s['off_by_one']} | {s['off_by_more']} |")
    lines += ["", "A jump counts as correct only if the server-reported index, the SHA-256 of the returned image "
              "and the number read from the picture all equal the requested index.", ""]
    for clip in report["clips"]:
        misses = clip["summary"]["misses"]
        lines += [f"## {clip['clip']} (`{clip['file']}`, {clip['frame_count']} frames, {clip['frame_rate_mode'].upper()})", "",
                  f"- Manifest timestamps equal an independent ffprobe run: **{clip['manifest_equals_ffprobe_pts']}**",
                  f"- Misses: **{len(misses)}**" + ("" if not misses else " (listed below)"), "",
                  "| # | Requested | Returned | On picture | PTS | Time (s) | Checksum | Result |", "|---:|---:|---:|---:|---:|---:|---|---|"]
        for j in clip["jumps"]:
            lines.append(f"| {j['jump']} | {j['requested_frame']} | {j['returned_frame']} | {j['burned_in_number']} | {j['pts']} | "
                         f"{j['timestamp_seconds']:.6f} | {'match' if j['checksum_ok'] else 'MISMATCH'} | "
                         f"{'correct' if j['correct'] else 'MISS'} |")
        naive = clip["naive_time_seek_simulation"]
        lines += ["", f"**Naive baseline (simulated, not a browser measurement)**: `{naive['formula']}` on the same 20 jumps: "
                  f"{naive['correct_frame']} correct, {naive['off_by_one']} off by one, {naive['off_by_more']} off by more.", ""]
        wrong = [row for row in naive["jumps"] if row["error_frames"] != 0]
        if wrong:
            lines += ["| Requested | Naive seek would show | Error (frames) |", "|---:|---:|---:|"]
            lines += [f"| {row['requested_frame']} | {row['frame_shown']} | {row['error_frames']:+d} |" for row in wrong]
            lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="20 random jumps per test clip against a running API")
    parser.add_argument("--api", default="http://localhost:8000", help="Base URL of the FrameSure API")
    parser.add_argument("--jumps", type=int, default=accuracy_service.DEFAULT_JUMPS)
    parser.add_argument("--seed", type=int, default=accuracy_service.DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "reports")
    args = parser.parse_args()

    videos = {video["kind"]: video for video in get_json(f"{args.api}/videos") if video["kind"] in CLIPS}
    missing = set(CLIPS) - set(videos)
    if missing:
        print(f"Test clips not found in the API: {sorted(missing)}. Did the demo seed run?", file=sys.stderr)
        return 2

    reader = FrameNumberReader(SAMPLE_DATA)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "api": args.api, "seed": args.seed, "machine": machine_description(),
        "clips": [check_clip(args.api, videos[kind], reader, args.jumps, args.seed) for kind in CLIPS],
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "frame_accuracy_api.json").write_text(json.dumps(report, indent=2) + "\n")
    (args.out / "frame_accuracy_api.md").write_text(to_markdown(report) + "\n")

    total_misses = 0
    for clip in report["clips"]:
        s = clip["summary"]
        total_misses += s["off_by_one"] + s["off_by_more"]
        print(f"{clip['clip']:<22} jumps={s['jumps_tested']} correct={s['correct_frame']} "
              f"off_by_one={s['off_by_one']} off_by_more={s['off_by_more']} "
              f"| naive t=n/fps: {clip['naive_time_seek_simulation']['correct_frame']} correct")
        for miss in s["misses"]:
            print(f"   MISS: requested {miss['requested_frame']}, returned {miss['returned_frame']}, "
                  f"picture shows {miss['burned_in_number']}, checksum_ok={miss['checksum_ok']}")
    print(f"Report written to {args.out}/frame_accuracy_api.(json|md)")
    return 1 if total_misses else 0


if __name__ == "__main__":
    sys.exit(main())
