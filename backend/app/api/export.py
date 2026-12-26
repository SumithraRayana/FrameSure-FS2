"""GET /videos/{id}/export: the COCO file."""
import re
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services import export_service
from app.services.video_service import get_video

router = APIRouter(tags=["export"])


@router.get("/videos/{video_id}/export", summary="Download all boxes of a video in COCO format")
def export_coco(
    video_id: int,
    include_empty_frames: bool = Query(
        False, description="Also list frames that have no boxes (default: annotated frames only)."),
    db: Session = Depends(get_db),
) -> JSONResponse:
    coco = export_service.build_coco(db, video_id, include_empty_frames=include_empty_frames)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(get_video(db, video_id).original_filename).stem)
    return JSONResponse(coco, headers={
        "Content-Disposition": f'attachment; filename="{stem or "video"}_coco.json"',
        "X-Annotation-Count": str(len(coco["annotations"])),
    })
