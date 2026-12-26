"""Bounding-box rules: every write is validated against the real frame."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models import Annotation, Category, Frame
from app.schemas.box import BoxCreate, BoxOut, BoxUpdate
from app.services.frame_service import get_frame, require_ready_video

# Floating-point slack when checking that a box ends inside the image.
BOUNDS_EPSILON_PX = 1e-6
MAX_BOXES_PER_REQUEST = 5000


def to_box_out(box: Annotation) -> BoxOut:
    return BoxOut(
        id=box.id, video_id=box.video_id, frame_index=box.frame_index,
        label=box.category.name, category_id=box.category_id,
        x=box.x, y=box.y, width=box.width, height=box.height, version=box.version,
        frame_pts=box.frame.pts, frame_timestamp_seconds=box.frame.timestamp_seconds,
        frame_checksum=box.frame.checksum,
        created_at=box.created_at, updated_at=box.updated_at)


def get_or_create_category(db: Session, name: str) -> Category:
    cleaned = " ".join(name.split()).lower()
    category = db.execute(select(Category).where(Category.name == cleaned)).scalar_one_or_none()
    if category is None:
        category = Category(name=cleaned)
        db.add(category)
        db.flush()
    return category


def list_categories(db: Session) -> list[Category]:
    return list(db.execute(select(Category).order_by(Category.id)).scalars())


def _check_inside_frame(x: float, y: float, width: float, height: float, frame: Frame) -> None:
    if x + width > frame.width + BOUNDS_EPSILON_PX or y + height > frame.height + BOUNDS_EPSILON_PX:
        raise ValidationError(
            f"Box (x={x:g}, y={y:g}, width={width:g}, height={height:g}) does not fit inside the "
            f"{frame.width}x{frame.height} frame. Coordinates are image pixels.")


def list_boxes(db: Session, video_id: int, *, frame: int | None = None,
               frame_start: int | None = None, frame_end: int | None = None) -> list[Annotation]:
    """Boxes of one frame, of a frame range, or (no filter) of the whole video."""
    require_ready_video(db, video_id)
    query = select(Annotation).where(Annotation.video_id == video_id)
    if frame is not None:
        get_frame(db, video_id, frame)        # 422 with a clear message if out of range
        query = query.where(Annotation.frame_index == frame)
    else:
        if frame_start is not None:
            query = query.where(Annotation.frame_index >= frame_start)
        if frame_end is not None:
            query = query.where(Annotation.frame_index <= frame_end)
    query = query.order_by(Annotation.frame_index, Annotation.id).limit(MAX_BOXES_PER_REQUEST)
    return list(db.execute(query).scalars())


def count_boxes_per_frame(db: Session, video_id: int) -> list[tuple[int, int]]:
    require_ready_video(db, video_id)
    rows = db.execute(
        select(Annotation.frame_index, func.count())
        .where(Annotation.video_id == video_id)
        .group_by(Annotation.frame_index).order_by(Annotation.frame_index)
    ).all()
    return [(frame_index, count) for frame_index, count in rows]


def create_box(db: Session, video_id: int, data: BoxCreate) -> Annotation:
    frame = get_frame(db, video_id, data.frame_index)
    if data.expected_frame_checksum and data.expected_frame_checksum != frame.checksum:
        raise ConflictError(
            f"Frame identity mismatch: the image you annotated is not frame {data.frame_index} "
            f"of video {video_id}. Reload the frame and draw the box again.")
    _check_inside_frame(data.x, data.y, data.width, data.height, frame)
    category = get_or_create_category(db, data.label)
    box = Annotation(video_id=video_id, frame_index=frame.frame_index, category_id=category.id,
                     x=data.x, y=data.y, width=data.width, height=data.height)
    db.add(box)
    db.commit()
    db.refresh(box)
    return box


def _get_box(db: Session, video_id: int, box_id: int, *, lock: bool = False) -> Annotation:
    query = select(Annotation).where(Annotation.id == box_id, Annotation.video_id == video_id)
    if lock:
        # Row lock: two simultaneous PATCHes on the same box are processed one
        # after the other, so the version check below cannot be raced.
        query = query.with_for_update(of=Annotation)
    box = db.execute(query).scalar_one_or_none()
    if box is None:
        raise NotFoundError(f"Box {box_id} does not exist on video {video_id}.")
    return box


def update_box(db: Session, video_id: int, data: BoxUpdate) -> Annotation:
    require_ready_video(db, video_id)
    box = _get_box(db, video_id, data.id, lock=True)
    if data.version is not None and data.version != box.version:
        db.rollback()
        raise ConflictError(
            f"Box {box.id} was changed by someone else (your version {data.version}, "
            f"current version {box.version}). Reload the frame to see the latest box.")
    x = box.x if data.x is None else data.x
    y = box.y if data.y is None else data.y
    width = box.width if data.width is None else data.width
    height = box.height if data.height is None else data.height
    _check_inside_frame(x, y, width, height, box.frame)
    box.x, box.y, box.width, box.height = x, y, width, height
    if data.label is not None:
        box.category_id = get_or_create_category(db, data.label).id
    box.version += 1
    db.commit()
    db.refresh(box)
    return box


def delete_box(db: Session, video_id: int, box_id: int) -> None:
    require_ready_video(db, video_id)
    box = _get_box(db, video_id, box_id)
    db.delete(box)
    db.commit()
