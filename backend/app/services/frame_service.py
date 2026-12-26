"""Look up frames by (video, frame_index)."""
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ValidationError
from app.models import Frame, Video
from app.services import storage
from app.services.video_service import get_video


def require_ready_video(db: Session, video_id: int) -> Video:
    video = get_video(db, video_id)
    if video.processing_status != "ready":
        raise ConflictError(f"Video {video_id} is not ready (status: {video.processing_status}).")
    return video


def get_frame(db: Session, video_id: int, frame_index: int) -> Frame:
    video = require_ready_video(db, video_id)
    frame = db.execute(
        select(Frame).where(Frame.video_id == video_id, Frame.frame_index == frame_index)
    ).scalar_one_or_none()
    if frame is None:
        raise ValidationError(
            f"frame_index {frame_index} is out of range for video {video_id} "
            f"(valid: 0..{video.total_frames - 1}).")
    return frame


def get_frame_image_path(frame: Frame) -> Path:
    return storage.resolve_inside_data_dir(frame.frame_path)


def get_manifest(db: Session, video_id: int) -> tuple[Video, list[tuple[int, float]]]:
    video = require_ready_video(db, video_id)
    rows = db.execute(
        select(Frame.pts, Frame.timestamp_seconds)
        .where(Frame.video_id == video_id).order_by(Frame.frame_index)
    ).all()
    return video, [(pts, seconds) for pts, seconds in rows]
