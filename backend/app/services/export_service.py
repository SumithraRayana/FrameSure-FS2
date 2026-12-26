"""COCO export.

COCO has three lists that reference each other by integer id:
  images      one entry per annotated frame        (id = frames.id)
  annotations one entry per box                    (image_id -> images.id)
  categories  one entry per label                  (annotation.category_id -> categories.id)

Boxes are stored in image pixels already, so `bbox` is copied without any
arithmetic: what was saved is exactly what is exported.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Annotation, Category, Frame
from app.services.frame_service import require_ready_video

EXPORT_FORMAT_VERSION = "1.0"


def frame_file_name(video_stem: str, frame_index: int) -> str:
    return f"{video_stem}/frame_{frame_index:06d}.jpg"


def build_coco(db: Session, video_id: int, *, include_empty_frames: bool = False) -> dict:
    video = require_ready_video(db, video_id)
    boxes = list(db.execute(
        select(Annotation).where(Annotation.video_id == video_id)
        .order_by(Annotation.frame_index, Annotation.id)).scalars())

    frame_query = select(Frame).where(Frame.video_id == video_id).order_by(Frame.frame_index)
    if not include_empty_frames:
        # A frame nobody annotated is "not reviewed", not "reviewed and empty".
        # Exporting it as an empty image would teach a model false negatives.
        frame_query = frame_query.where(
            Frame.frame_index.in_({box.frame_index for box in boxes}))
    frames = list(db.execute(frame_query).scalars())
    image_id_by_frame = {frame.frame_index: frame.id for frame in frames}

    stem = Path(video.original_filename).stem or f"video_{video.id}"
    now = datetime.now(timezone.utc)
    return {
        "info": {
            "description": f"FrameSure export of '{video.original_filename}'",
            "version": EXPORT_FORMAT_VERSION,
            "year": now.year,
            "contributor": "FrameSure",
            "date_created": now.isoformat(timespec="seconds"),
            "video": {
                "id": video.id, "original_filename": video.original_filename,
                "frame_count": video.total_frames, "frame_rate_mode": video.frame_rate_mode,
                "nominal_fps": video.nominal_fps, "time_base": video.time_base,
            },
        },
        "licenses": [],
        "images": [
            {
                "id": frame.id,
                "file_name": frame_file_name(stem, frame.frame_index),
                "width": frame.width,
                "height": frame.height,
                # Extra keys (allowed by COCO) that pin the exact frame identity.
                "video_id": video.id,
                "frame_index": frame.frame_index,
                "pts": frame.pts,
                "timestamp_seconds": frame.timestamp_seconds,
                "sha256": frame.checksum,
            }
            for frame in frames
        ],
        "annotations": [
            {
                "id": box.id,
                "image_id": image_id_by_frame[box.frame_index],
                "category_id": box.category_id,
                "bbox": [box.x, box.y, box.width, box.height],
                "area": box.width * box.height,
                "iscrowd": 0,
                "segmentation": [],
            }
            for box in boxes
        ],
        "categories": [
            {"id": category.id, "name": category.name, "supercategory": "object"}
            for category in db.execute(select(Category).order_by(Category.id)).scalars()
        ],
    }
