"""Video ingest: validate -> store -> probe -> extract frames -> save manifest."""
from __future__ import annotations

import logging
import shutil
import uuid
from pathlib import Path
from typing import BinaryIO

import cv2
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import (AppError, NotFoundError, PayloadTooLargeError, UnsupportedMediaError,
                             VideoProcessingError)
from app.models import Annotation, Frame, Video
from app.services import storage
from app.video_processing.extract import ExtractionResult, extract_frames
from app.video_processing.probe import probe_stream

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}
# Browsers and curl do not agree on MIME types, so this is only a first filter.
# The real test is whether ffprobe finds a decodable video stream.
ALLOWED_MIME_PREFIXES = ("video/", "application/octet-stream")
UPLOAD_CHUNK_BYTES = 1024 * 1024


def _safe_extension(original_filename: str) -> str:
    extension = Path(original_filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise UnsupportedMediaError(
            f"Unsupported file type '{extension or '(none)'}'. Allowed: {allowed}.")
    return extension


def save_upload_to_temp(stream: BinaryIO, original_filename: str, mime_type: str) -> Path:
    """Copy the upload to a temp file in chunks, enforcing type and size limits.

    The user's file name is never used as a path: only its extension is kept.
    """
    extension = _safe_extension(original_filename)
    if not mime_type.startswith(ALLOWED_MIME_PREFIXES):
        raise UnsupportedMediaError(f"Unsupported content type '{mime_type}'. Send a video file.")
    settings = get_settings()
    temp_dir = storage.data_dir() / "tmp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = temp_dir / f"{uuid.uuid4().hex}{extension}"
    written = 0
    try:
        with temp_path.open("wb") as out:
            while chunk := stream.read(UPLOAD_CHUNK_BYTES):
                written += len(chunk)
                if written > settings.max_upload_bytes:
                    raise PayloadTooLargeError(
                        f"File is larger than the {settings.max_upload_mb} MB upload limit.")
                out.write(chunk)
        if written == 0:
            raise VideoProcessingError("The uploaded file is empty.")
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    return temp_path


def ingest_video(db: Session, source: Path, *, original_filename: str, mime_type: str,
                 kind: str = "upload", move_source: bool = True) -> Video:
    """Turn a video file on disk into a ready Video row with a full frame manifest.

    Steps (each failure leaves nothing behind):
      1. ffprobe: is it a video? how long?
      2. INSERT videos row with status 'processing' (gives us the id).
      3. Move/copy the file to DATA_DIR/videos/<id>/original.<ext>.
      4. ffmpeg: decode every frame to JPEG and collect (index, pts).
      5. INSERT one frames row per image, mark the video 'ready'.
    """
    settings = get_settings()
    extension = _safe_extension(original_filename)
    try:
        info = probe_stream(source)
        if info.duration_seconds and info.duration_seconds > settings.max_video_seconds:
            raise PayloadTooLargeError(
                f"Video is {info.duration_seconds:.0f} s long; the limit is "
                f"{settings.max_video_seconds:.0f} s. This tool is built for short clips.")
    except AppError:
        if move_source:
            source.unlink(missing_ok=True)
        raise

    video = Video(original_filename=Path(original_filename).name[:255], mime_type=mime_type[:100],
                  file_size=source.stat().st_size, kind=kind, processing_status="processing")
    db.add(video)
    db.commit()            # committed early so a crash leaves a visible 'processing' row

    target_dir = storage.video_dir(video.id)
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        stored = target_dir / f"original{extension}"
        if move_source:
            shutil.move(str(source), stored)
        else:
            shutil.copyfile(source, stored)

        extraction = extract_frames(
            stored, target_dir / "frames", jpeg_quality=settings.jpeg_quality,
            timeout_seconds=settings.ffmpeg_timeout_seconds, max_frames=settings.max_frames)
        _store_manifest(db, video, extraction, stored, info.r_frame_rate, info.average_fps)
        db.commit()
    except Exception as exc:
        # Undo everything: no half-processed video may stay in the library.
        db.rollback()
        storage.remove_video_files(video.id)
        db.delete(video)
        db.commit()
        if move_source:
            source.unlink(missing_ok=True)
        if isinstance(exc, AppError):
            raise
        logger.exception("Unexpected error while processing video %s", video.id)
        raise VideoProcessingError("Unexpected error while processing the video.") from exc

    logger.info("Video %s ready: %s frames, %s", video.id, video.total_frames, video.frame_rate_mode)
    return video


def _store_manifest(db: Session, video: Video, extraction: ExtractionResult, stored: Path,
                    nominal_fps: str, average_fps: float | None) -> None:
    frames_dir = stored.parent / "frames"
    first_image = cv2.imread(str(frames_dir / extraction.frames[0].file_name))
    if first_image is None:
        raise VideoProcessingError("Extracted frame could not be read back.")
    # Dimensions come from the extracted image (not from ffprobe) because
    # ffmpeg applies rotation metadata: a portrait phone clip is stored rotated.
    height, width = first_image.shape[:2]
    relative_dir = frames_dir.relative_to(storage.data_dir())

    db.add_all([
        Frame(video_id=video.id, frame_index=frame.frame_index, pts=frame.pts,
              timestamp_seconds=frame.timestamp_seconds, width=width, height=height,
              frame_path=str(relative_dir / frame.file_name), checksum=frame.checksum)
        for frame in extraction.frames
    ])
    first, last = extraction.frames[0], extraction.frames[-1]
    min_gap, max_gap = extraction.gap_range_ms()
    # Duration = last timestamp - first + one typical frame gap (the last frame is shown too).
    typical_gap = (min_gap or 0.0) / 1000
    video.filename = stored.name
    video.storage_path = str(stored.relative_to(storage.data_dir()))
    video.duration = last.timestamp_seconds - first.timestamp_seconds + typical_gap
    video.nominal_fps = nominal_fps
    video.average_fps = average_fps
    video.time_base = f"{extraction.time_base.numerator}/{extraction.time_base.denominator}"
    video.frame_rate_mode = extraction.frame_rate_mode
    video.min_frame_gap_ms, video.max_frame_gap_ms = min_gap, max_gap
    video.width, video.height = width, height
    video.total_frames = len(extraction.frames)
    video.processing_status = "ready"


def get_video(db: Session, video_id: int) -> Video:
    video = db.get(Video, video_id)
    if video is None:
        raise NotFoundError(f"Video {video_id} does not exist.")
    return video


def list_videos(db: Session) -> list[tuple[Video, int]]:
    """Every video with its number of saved boxes (one query, no N+1)."""
    box_counts = (select(Annotation.video_id, func.count().label("box_count"))
                  .group_by(Annotation.video_id).subquery())
    rows = db.execute(
        select(Video, func.coalesce(box_counts.c.box_count, 0))
        .outerjoin(box_counts, box_counts.c.video_id == Video.id)
        .order_by(Video.id)
    ).all()
    return [(video, count) for video, count in rows]


def delete_video(db: Session, video_id: int) -> None:
    video = get_video(db, video_id)
    db.delete(video)        # frames and annotations go with it (ON DELETE CASCADE)
    db.commit()
    storage.remove_video_files(video_id)


def fail_interrupted_videos(db: Session) -> int:
    """At startup: a video still 'processing' means the server died mid-ingest."""
    result = db.execute(
        update(Video).where(Video.processing_status == "processing")
        .values(processing_status="failed",
                error_message="Processing was interrupted. Delete this video and upload it again."))
    db.commit()
    return result.rowcount
