"""Accuracy diagnostics: prove on demand that 'frame N' returns picture N."""
from functools import lru_cache

from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.services import accuracy_service, frame_service

router = APIRouter(tags=["diagnostics"])
BURNED_IN_KINDS = {"test_cfr", "test_vfr"}
MAX_JUMPS = 200
MAX_SNAPSHOT_BYTES = 8 * 1024 * 1024


@lru_cache
def get_reader():
    from app.video_processing.frame_number_reader import FrameNumberReader
    return FrameNumberReader(get_settings().sample_data_dir)


class AccuracyCheckOut(BaseModel):
    video_id: int
    seed: int
    burned_in_numbers_checked: bool
    summary: dict
    results: list[dict]


class NumberReadingOut(BaseModel):
    number: int | None
    digits: str
    min_score: float


@router.post("/videos/{video_id}/accuracy-check", response_model=AccuracyCheckOut,
             summary="Run N random frame jumps against this video and report every miss")
def accuracy_check(video_id: int, jumps: int = Query(20, ge=2, le=MAX_JUMPS),
                   seed: int = Query(accuracy_service.DEFAULT_SEED),
                   db: Session = Depends(get_db)) -> AccuracyCheckOut:
    video = frame_service.require_ready_video(db, video_id)
    reader = get_reader() if video.kind in BURNED_IN_KINDS else None

    def fetch(frame_index: int) -> accuracy_service.FetchedFrame:
        frame = frame_service.get_frame(db, video_id, frame_index)
        return accuracy_service.FetchedFrame(
            reported_index=frame.frame_index, reported_checksum=frame.checksum, pts=frame.pts,
            timestamp_seconds=frame.timestamp_seconds,
            image_bytes=frame_service.get_frame_image_path(frame).read_bytes())

    requested = accuracy_service.pick_jumps(video.total_frames, jumps, seed)
    results = accuracy_service.run_jumps(requested, fetch, reader)
    return AccuracyCheckOut(
        video_id=video_id, seed=seed, burned_in_numbers_checked=reader is not None,
        summary=accuracy_service.summarize(results),
        results=[result.__dict__ for result in results])


@router.post("/diagnostics/read-frame-number", response_model=NumberReadingOut,
             summary="Read the burned-in frame number from a picture of a test clip")
def read_frame_number(image: UploadFile = File(...)) -> NumberReadingOut:
    """Used by the Seek Lab: the browser sends what its <video> element shows."""
    reading = get_reader().read_bytes(image.file.read(MAX_SNAPSHOT_BYTES))
    return NumberReadingOut(number=reading.number, digits=reading.digits,
                            min_score=round(reading.min_score, 4))
