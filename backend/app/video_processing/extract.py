"""Decode a video into one JPEG per frame and build the frame manifest.

This file is the heart of the frame-accuracy design.

One single ffmpeg process does two things at the same time:
  * writes frame N to   <frames_dir>/00000N.jpg   (image2 muxer, -start_number 0)
  * logs, through the `showinfo` filter, "n:N pts:P" for the frame it is
    about to write.
Because both come from the same pass over the same decoded frames, file N
and manifest row N cannot disagree.

`-fps_mode passthrough` is essential: without it ffmpeg would duplicate or
drop frames to force a constant output rate, and a variable-frame-rate clip
would get invented frames.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from app.core.errors import VideoProcessingError

FRAME_FILE_PATTERN = "%06d.jpg"
_SHOWINFO_FRAME = re.compile(r"Parsed_showinfo.*?\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s")
_SHOWINFO_TIME_BASE = re.compile(r"Parsed_showinfo.*?config in time_base:\s*(\d+)/(\d+)")
# A pts gap is "the same" as another when they differ by at most this many ticks.
# MP4 timestamps are exact integers, so 1 tick only absorbs container rounding.
GAP_TOLERANCE_TICKS = 1


@dataclass(frozen=True)
class ExtractedFrame:
    frame_index: int
    pts: int
    timestamp_seconds: float
    file_name: str
    checksum: str


@dataclass(frozen=True)
class ExtractionResult:
    frames: list[ExtractedFrame]
    time_base: Fraction

    @property
    def gaps_ticks(self) -> list[int]:
        pts = [frame.pts for frame in self.frames]
        return [b - a for a, b in zip(pts, pts[1:])]

    @property
    def frame_rate_mode(self) -> str:
        """'cfr' if every gap between neighbouring frames is equal, else 'vfr'."""
        gaps = self.gaps_ticks
        if not gaps:
            return "cfr"
        return "cfr" if max(gaps) - min(gaps) <= GAP_TOLERANCE_TICKS else "vfr"

    def gap_range_ms(self) -> tuple[float | None, float | None]:
        gaps = self.gaps_ticks
        if not gaps:
            return None, None
        to_ms = float(self.time_base) * 1000
        return min(gaps) * to_ms, max(gaps) * to_ms


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_frames(video_path: Path, frames_dir: Path, *, jpeg_quality: int,
                   timeout_seconds: int, max_frames: int) -> ExtractionResult:
    frames_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "info", "-nostats",
        "-i", str(video_path),
        "-map", "0:v:0",
        "-vf", "showinfo",
        "-fps_mode", "passthrough",          # one output image per decoded frame, nothing invented
        "-frames:v", str(max_frames + 1),    # stop early on absurdly long input
        "-q:v", str(jpeg_quality),
        "-start_number", "0",
        str(frames_dir / FRAME_FILE_PATTERN),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        raise VideoProcessingError("Frame extraction timed out.") from exc
    if result.returncode != 0:
        raise VideoProcessingError("ffmpeg could not decode this video.")

    time_base_match = _SHOWINFO_TIME_BASE.search(result.stderr)
    if not time_base_match:
        raise VideoProcessingError("Could not determine the video time base.")
    time_base = Fraction(int(time_base_match.group(1)), int(time_base_match.group(2)))

    manifest = [(int(n), int(pts)) for n, pts in _SHOWINFO_FRAME.findall(result.stderr)]
    files = sorted(frames_dir.glob("*.jpg"))
    if not manifest:
        raise VideoProcessingError("The video contains no decodable frames.")
    if len(manifest) > max_frames:
        raise VideoProcessingError(
            f"The video has more than {max_frames} frames; this tool is built for short clips.")
    # Consistency checks: these should never fail, and if they do we refuse
    # the video rather than store a manifest we cannot trust.
    if len(files) != len(manifest):
        raise VideoProcessingError(
            f"Frame manifest mismatch: {len(manifest)} timestamps but {len(files)} images.")
    if [n for n, _ in manifest] != list(range(len(manifest))):
        raise VideoProcessingError("Frame manifest is not a gap-free 0..N-1 sequence.")
    pts_values = [pts for _, pts in manifest]
    if any(b <= a for a, b in zip(pts_values, pts_values[1:])):
        raise VideoProcessingError("Frame timestamps are not strictly increasing.")

    frames = [
        ExtractedFrame(
            frame_index=index,
            pts=pts,
            timestamp_seconds=float(pts * time_base),   # exact rational, then one float conversion
            file_name=path.name,
            checksum=sha256_file(path),
        )
        for (index, pts), path in zip(manifest, files)
    ]
    return ExtractionResult(frames=frames, time_base=time_base)
