"""ffprobe wrappers: read stream facts and per-frame timestamps from a file."""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from app.core.errors import VideoProcessingError

PROBE_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class StreamInfo:
    codec_name: str
    width: int
    height: int
    r_frame_rate: str            # "nominal" rate guessed by ffprobe, e.g. "30000/1001"
    avg_frame_rate: str          # frames / duration, as a fraction string
    time_base: str               # e.g. "1/90000"
    duration_seconds: float | None

    @property
    def average_fps(self) -> float | None:
        try:
            return float(Fraction(self.avg_frame_rate))
        except (ValueError, ZeroDivisionError):
            return None


def _run_ffprobe(args: list[str], path: Path) -> dict:
    # List form + no shell: the file name can never be interpreted as a command.
    cmd = ["ffprobe", "-v", "error", *args, "-of", "json", str(path)]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=PROBE_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as exc:
        raise VideoProcessingError("ffprobe timed out while reading the file") from exc
    if result.returncode != 0:
        raise VideoProcessingError(
            "The file could not be read as a video (it may be corrupted or not a video at all).")
    return json.loads(result.stdout or "{}")


def probe_stream(path: Path) -> StreamInfo:
    """Facts about the first video stream. Raises if there is none."""
    data = _run_ffprobe([
        "-select_streams", "v:0",
        "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,time_base,duration"
        ":format=duration",
    ], path)
    streams = data.get("streams") or []
    if not streams:
        raise VideoProcessingError("The file contains no video stream.")
    stream = streams[0]
    raw_duration = stream.get("duration") or data.get("format", {}).get("duration")
    try:
        duration = float(raw_duration) if raw_duration is not None else None
    except ValueError:
        duration = None
    return StreamInfo(
        codec_name=stream.get("codec_name", "unknown"),
        width=int(stream.get("width") or 0),
        height=int(stream.get("height") or 0),
        r_frame_rate=stream.get("r_frame_rate", "0/0"),
        avg_frame_rate=stream.get("avg_frame_rate", "0/0"),
        time_base=stream.get("time_base", "1/1"),
        duration_seconds=duration,
    )


def probe_frame_pts(path: Path) -> list[int]:
    """Presentation timestamps of every frame, in display order.

    This is an INDEPENDENT second opinion: extraction builds its own manifest
    from ffmpeg's showinfo filter, and the tests compare the two.
    """
    data = _run_ffprobe(["-select_streams", "v:0",
                         "-show_entries", "frame=pts,best_effort_timestamp"], path)
    pts_list: list[int] = []
    for frame in data.get("frames", []):
        value = frame.get("pts", frame.get("best_effort_timestamp"))
        if value in (None, "N/A"):
            raise VideoProcessingError("A frame has no presentation timestamp.")
        pts_list.append(int(value))
    return pts_list
