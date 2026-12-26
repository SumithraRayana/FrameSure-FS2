#!/usr/bin/env python3
"""Generate the two ground-truth test clips for the frame-accuracy proof.

Run:  python scripts/generate_test_videos.py            (writes into sample_data/)

Outputs
-------
sample_data/test_cfr_30000_1001.mp4   constant frame rate, exactly 30000/1001 fps
sample_data/test_vfr.mp4              genuinely variable frame rate
sample_data/digit_templates.png       the ten digits rendered by the same filter
sample_data/burn_in_layout.json       where the digits sit on the picture
sample_data/test_clips_ffprobe.json   ffprobe evidence (frame gaps) for both clips

Ground truth
------------
Every frame carries its own zero-based index, drawn by ffmpeg's drawtext
filter as four fixed-position digits (0000, 0001, ...).  The number is drawn
AFTER all frame dropping/joining, so "the number on the picture" is exactly
"the position of this frame in the final file".

Only the Python standard library and the ffmpeg/ffprobe binaries are needed.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "sample_data"

WIDTH, HEIGHT = 640, 360
DURATION_SECONDS = 15

# --- burned-in number layout (image pixels). The reader in
# backend/app/video_processing/frame_number_reader.py loads these values from
# burn_in_layout.json, so the two can never disagree.
DIGIT_COUNT = 4
DIGIT_FONT_SIZE = 44
CELL_WIDTH = 32          # horizontal distance between digit origins
CELL_HEIGHT = 48
FIRST_CELL_X = 132
CELL_Y = 8
PANEL_WIDTH = FIRST_CELL_X + DIGIT_COUNT * CELL_WIDTH + 12
PANEL_HEIGHT = CELL_Y * 2 + CELL_HEIGHT

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
    "/Library/Fonts/DejaVuSansMono-Bold.ttf",
    "C:/Windows/Fonts/DejaVuSansMono-Bold.ttf",
]


def find_font() -> str:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    sys.exit(
        "DejaVuSansMono-Bold.ttf not found. Install the DejaVu fonts "
        "(Debian/Ubuntu: apt-get install fonts-dejavu-core) or run this "
        "script inside the api container: "
        "docker compose run --rm api python scripts/generate_test_videos.py"
    )


def run(cmd: list[str]) -> str:
    """Run a command without a shell (no injection risk) and return stdout."""
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"Command failed: {' '.join(cmd)}\n{result.stderr[-2000:]}")
    return result.stdout


def font_arg(font: str) -> str:
    # ':' and '\' are special inside a filter option value.
    return font.replace("\\", "/").replace(":", "\\:")


def burn_in_filters(font: str, frame_expr: str = "n") -> str:
    """drawbox + drawtext chain that prints `frame_expr` as 4 fixed digits.

    Each digit is its own drawtext at a known x position, so the reader can
    crop exact cells instead of guessing glyph widths.
    """
    f = font_arg(font)
    parts = [
        f"drawbox=x=0:y=0:w={PANEL_WIDTH}:h={PANEL_HEIGHT}:color=black:t=fill",
        f"drawtext=fontfile={f}:text=FRAME:fontsize=26:fontcolor=white:x=12:y=22",
    ]
    for position in range(DIGIT_COUNT):
        power = 10 ** (DIGIT_COUNT - 1 - position)
        x = FIRST_CELL_X + position * CELL_WIDTH
        # %{eif:EXPR:d} prints an integer expression evaluated per frame.
        text = f"%{{eif\\:mod(trunc(({frame_expr})/{power})\\,10)\\:d}}"
        parts.append(
            f"drawtext=fontfile={f}:text='{text}':fontsize={DIGIT_FONT_SIZE}"
            f":fontcolor=white:x={x}:y={CELL_Y}"
        )
    # Human-readable presentation time, bottom-left (not used by the reader).
    parts.append(
        f"drawbox=x=0:y={HEIGHT - 34}:w=250:h=34:color=black@0.7:t=fill"
    )
    parts.append(
        f"drawtext=fontfile={f}:text='pts %{{pts\\:flt}} s':fontsize=20"
        f":fontcolor=yellow:x=10:y={HEIGHT - 28}"
    )
    return ",".join(parts)


ENCODE_ARGS = [
    "-c:v", "libx264", "-preset", "medium", "-crf", "23",
    "-pix_fmt", "yuv420p",
    "-g", "48",                       # keyframe every 48 frames -> most jumps land between keyframes
    "-bf", "2",                       # B-frames on purpose: decode order != display order
    "-map_metadata", "-1",
    "-fflags", "+bitexact", "-flags:v", "+bitexact",
    "-movflags", "+faststart",
    "-an",
]


def make_cfr(out_path: Path, font: str) -> None:
    source = f"testsrc2=size={WIDTH}x{HEIGHT}:rate=30000/1001:duration={DURATION_SECONDS}"
    run([
        "ffmpeg", "-nostdin", "-y", "-v", "error",
        "-f", "lavfi", "-i", source,
        "-vf", burn_in_filters(font),
        "-fps_mode", "cfr", "-r", "30000/1001",
        "-video_track_timescale", "30000",
        *ENCODE_ARGS, str(out_path),
    ])


def make_vfr(out_path: Path, font: str) -> None:
    """Join three parts with different frame rates, then drop irregular frames.

    Both tricks from the assignment are used together:
      1. concat of 24 fps, 30000/1001 fps and 15 fps segments;
      2. `select` removes frames in an irregular pattern while every surviving
         frame keeps its ORIGINAL timestamp (no setpts afterwards).
    The frame number is drawn last, so it counts frames of the final file.
    """
    seg = DURATION_SECONDS / 3
    inputs: list[str] = []
    for rate in ("24", "30000/1001", "15"):
        inputs += ["-f", "lavfi", "-i",
                   f"testsrc2=size={WIDTH}x{HEIGHT}:rate={rate}:duration={seg}"]
    drop = "not(eq(mod(n\\,7)\\,3)+eq(mod(n\\,11)\\,5)+eq(mod(n\\,13)\\,12))"
    graph = (
        "[0:v][1:v][2:v]concat=n=3:v=1:a=0[joined];"
        f"[joined]select='{drop}'[kept];"
        f"[kept]{burn_in_filters(font)}[out]"
    )
    run([
        "ffmpeg", "-nostdin", "-y", "-v", "error", *inputs,
        "-filter_complex", graph, "-map", "[out]",
        "-fps_mode", "vfr",               # keep the varying timestamps
        "-video_track_timescale", "90000",
        *ENCODE_ARGS, str(out_path),
    ])


def make_digit_templates(out_path: Path, font: str) -> None:
    """Render 0..9 once each through the SAME drawtext path as the clips.

    Frame n of a 10-frame source shows digit n in every cell; we crop cell 0
    of each frame and tile them into one 10-cell PNG strip.
    """
    digits_expr = "n*1111"            # 0000, 1111, 2222 ... 9999
    graph = (
        f"color=c=gray:size={WIDTH}x{HEIGHT}:rate=10:duration=1,"
        f"{burn_in_filters(font, digits_expr)},"
        f"crop={CELL_WIDTH}:{CELL_HEIGHT}:{FIRST_CELL_X}:{CELL_Y},"
        "format=gray,tile=10x1"
    )
    run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "lavfi", "-i", graph,
         "-frames:v", "1", "-update", "1", str(out_path)])


def probe_frames(path: Path) -> dict:
    """ffprobe evidence: the set of gaps between consecutive frame timestamps."""
    raw = json.loads(run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,time_base,nb_frames,duration"
        ":frame=pts",
        "-of", "json", str(path),
    ]))
    stream = raw["streams"][0]
    time_base = Fraction(stream["time_base"])
    pts = [int(frame["pts"]) for frame in raw["frames"]]
    gaps = [b - a for a, b in zip(pts, pts[1:])]
    histogram: dict[str, int] = {}
    for gap in gaps:
        histogram[str(gap)] = histogram.get(str(gap), 0) + 1
    return {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "codec": stream["codec_name"],
        "width": stream["width"],
        "height": stream["height"],
        "r_frame_rate": stream["r_frame_rate"],
        "avg_frame_rate": stream["avg_frame_rate"],
        "time_base": stream["time_base"],
        "frame_count": len(pts),
        "duration_seconds": float(stream["duration"]),
        "distinct_gap_count": len(histogram),
        "gap_histogram_ticks": dict(sorted(histogram.items(), key=lambda kv: int(kv[0]))),
        "min_gap_ms": round(float(min(gaps) * time_base) * 1000, 3),
        "max_gap_ms": round(float(max(gaps) * time_base) * 1000, 3),
        "is_variable_frame_rate": len(histogram) > 1,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    for binary in ("ffmpeg", "ffprobe"):
        if shutil.which(binary) is None:
            sys.exit(f"{binary} is not installed or not on PATH")
    font = find_font()
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    cfr, vfr = out / "test_cfr_30000_1001.mp4", out / "test_vfr.mp4"
    make_cfr(cfr, font)
    make_vfr(vfr, font)
    make_digit_templates(out / "digit_templates.png", font)

    layout = {
        "digit_count": DIGIT_COUNT, "cell_width": CELL_WIDTH,
        "cell_height": CELL_HEIGHT, "first_cell_x": FIRST_CELL_X,
        "cell_y": CELL_Y, "frame_width": WIDTH, "frame_height": HEIGHT,
        "templates_file": "digit_templates.png",
    }
    (out / "burn_in_layout.json").write_text(json.dumps(layout, indent=2) + "\n")

    report = {"cfr": probe_frames(cfr), "vfr": probe_frames(vfr)}
    (out / "test_clips_ffprobe.json").write_text(json.dumps(report, indent=2) + "\n")

    cfr_ok = (report["cfr"]["r_frame_rate"] == "30000/1001"
              and not report["cfr"]["is_variable_frame_rate"])
    vfr_ok = report["vfr"]["is_variable_frame_rate"]
    for name, info in report.items():
        print(f"{name}: {info['frame_count']} frames, {info['size_bytes'] / 1e6:.2f} MB, "
              f"r_frame_rate={info['r_frame_rate']}, distinct gaps={info['distinct_gap_count']}, "
              f"gap range {info['min_gap_ms']}..{info['max_gap_ms']} ms")
    if not (cfr_ok and vfr_ok):
        sys.exit("ffprobe check FAILED: clips do not have the required frame-rate properties")
    print("ffprobe check passed: CFR clip is exactly 30000/1001, VFR clip gaps really vary.")


if __name__ == "__main__":
    main()
