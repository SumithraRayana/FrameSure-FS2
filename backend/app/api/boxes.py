"""Bounding-box endpoints. All four verbs live on /videos/{id}/boxes as the task requires."""
from fastapi import APIRouter, Body, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ValidationError
from app.schemas.box import (BoxCreate, BoxDeleteBody, BoxOut, BoxUpdate, CategoryCreate,
                             CategoryOut, FrameBoxCount)
from app.services import box_service

router = APIRouter(tags=["boxes"])


@router.get("/videos/{video_id}/boxes", response_model=list[BoxOut],
            summary="Read boxes of one frame, a frame range, or the whole video")
def list_boxes(
    video_id: int,
    frame: int | None = Query(None, ge=0, description="Only this frame (zero-based)."),
    frame_start: int | None = Query(None, ge=0, description="Range start, inclusive."),
    frame_end: int | None = Query(None, ge=0, description="Range end, inclusive."),
    db: Session = Depends(get_db),
) -> list[BoxOut]:
    boxes = box_service.list_boxes(db, video_id, frame=frame, frame_start=frame_start,
                                   frame_end=frame_end)
    return [box_service.to_box_out(box) for box in boxes]


@router.get("/videos/{video_id}/boxes/summary", response_model=list[FrameBoxCount],
            summary="How many boxes each annotated frame has (for the timeline)")
def boxes_summary(video_id: int, db: Session = Depends(get_db)) -> list[FrameBoxCount]:
    return [FrameBoxCount(frame_index=frame_index, count=count)
            for frame_index, count in box_service.count_boxes_per_frame(db, video_id)]


@router.post("/videos/{video_id}/boxes", response_model=BoxOut, status_code=201,
             summary="Save a new box on a frame")
def create_box(video_id: int, data: BoxCreate, db: Session = Depends(get_db)) -> BoxOut:
    return box_service.to_box_out(box_service.create_box(db, video_id, data))


@router.patch("/videos/{video_id}/boxes", response_model=BoxOut,
              summary="Move, resize or relabel a box (body carries the box `id`)")
def update_box(video_id: int, data: BoxUpdate, db: Session = Depends(get_db)) -> BoxOut:
    return box_service.to_box_out(box_service.update_box(db, video_id, data))


@router.delete("/videos/{video_id}/boxes", status_code=204,
               summary="Delete a box: `?box_id=7` (or JSON body `{\"id\": 7}`)")
def delete_box(
    video_id: int,
    box_id: int | None = Query(None, description="Id of the box to delete."),
    body: BoxDeleteBody | None = Body(None),
    db: Session = Depends(get_db),
) -> Response:
    target = box_id if box_id is not None else (body.id if body else None)
    if target is None:
        raise ValidationError("Say which box to delete: ?box_id=<id> or a JSON body {\"id\": <id>}.")
    box_service.delete_box(db, video_id, target)
    return Response(status_code=204)


@router.get("/categories", response_model=list[CategoryOut], tags=["categories"],
            summary="All labels")
def list_categories(db: Session = Depends(get_db)) -> list[CategoryOut]:
    return [CategoryOut.model_validate(c) for c in box_service.list_categories(db)]


@router.post("/categories", response_model=CategoryOut, status_code=201, tags=["categories"],
             summary="Add a label (idempotent: an existing name is returned as is)")
def create_category(data: CategoryCreate, db: Session = Depends(get_db)) -> CategoryOut:
    category = box_service.get_or_create_category(db, data.name)
    db.commit()
    return CategoryOut.model_validate(category)
