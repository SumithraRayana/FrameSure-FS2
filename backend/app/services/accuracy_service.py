"""Random-jump accuracy check, shared by the API, the CLI script and the tests.

For each jump we ask for frame N the same way the player does and record:
  * the frame index the server says it returned,
  * whether the returned bytes hash to the checksum stored at extraction time,
  * (test clips only) the number that is physically drawn on the picture.
A jump is "correct" only if every available check agrees with N.
"""
from __future__ import annotations

import hashlib
import random
from collections.abc import Callable
from dataclasses import asdict, dataclass

from app.video_processing.frame_number_reader import FrameNumberReader

DEFAULT_JUMPS = 20
DEFAULT_SEED = 2026


@dataclass(frozen=True)
class FetchedFrame:
    """What one frame request returned (from HTTP headers + body)."""
    reported_index: int
    reported_checksum: str
    pts: int
    timestamp_seconds: float
    image_bytes: bytes


@dataclass(frozen=True)
class JumpResult:
    jump: int
    requested_frame: int
    returned_frame: int
    burned_in_number: int | None       # None = this clip has no burned-in numbers / unreadable
    reader_score: float | None
    pts: int
    timestamp_seconds: float
    checksum_ok: bool
    error_frames: int | None           # burned_in_number - requested_frame
    correct: bool


def pick_jumps(frame_count: int, jumps: int = DEFAULT_JUMPS, seed: int = DEFAULT_SEED) -> list[int]:
    """Deterministic 'random' frame numbers: same seed -> same jumps on every machine.

    Frames 0 and last are always included: the two classic off-by-one spots.
    """
    rng = random.Random(seed)
    middle = rng.sample(range(1, frame_count - 1), k=min(jumps - 2, frame_count - 2))
    picks = [0, frame_count - 1, *middle][:jumps]
    rng.shuffle(picks)
    return picks


def run_jumps(requested: list[int], fetch: Callable[[int], FetchedFrame],
              reader: FrameNumberReader | None) -> list[JumpResult]:
    results = []
    for jump_number, frame_index in enumerate(requested, start=1):
        fetched = fetch(frame_index)
        checksum_ok = hashlib.sha256(fetched.image_bytes).hexdigest() == fetched.reported_checksum
        burned, score, error = None, None, None
        if reader is not None:
            reading = reader.read_bytes(fetched.image_bytes)
            burned, score = reading.number, round(reading.min_score, 4)
            error = None if burned is None else burned - frame_index
        correct = (fetched.reported_index == frame_index and checksum_ok
                   and (reader is None or burned == frame_index))
        results.append(JumpResult(
            jump=jump_number, requested_frame=frame_index, returned_frame=fetched.reported_index,
            burned_in_number=burned, reader_score=score, pts=fetched.pts,
            timestamp_seconds=fetched.timestamp_seconds, checksum_ok=checksum_ok,
            error_frames=error, correct=correct))
    return results


def summarize(results: list[JumpResult]) -> dict:
    """The four numbers of the assignment's results table, plus every miss."""
    def distance(result: JumpResult) -> int | None:
        if result.correct:
            return 0
        if result.error_frames is not None:
            return abs(result.error_frames)
        return abs(result.returned_frame - result.requested_frame) or None

    distances = [distance(result) for result in results]
    return {
        "jumps_tested": len(results),
        "correct_frame": sum(1 for d in distances if d == 0),
        "off_by_one": sum(1 for d in distances if d == 1),
        # Unreadable or checksum-only failures count here: never hide a miss.
        "off_by_more": sum(1 for d in distances if d is None or d > 1),
        "misses": [asdict(result) for result in results if not result.correct],
    }
