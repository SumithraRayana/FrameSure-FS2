"""Frame endpoints: the player asks for frames by index, never by time."""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.video import FrameManifest, FrameOut
from app.services import frame_service

router = APIRouter(prefix="/videos/{video_id}/frames", tags=["frames"])

# Frames are NOT cached by the browser's HTTP cache. A URL like /videos/4/frames/0/image
# can mean a different picture after the database is reset (ids start again
# at 1), and a stale cached picture under the right index is exactly the bug
# this tool exists to prevent. The player keeps its own short in-memory cache.
NO_HTTP_CACHE = "no-store"


@router.get("", response_model=FrameManifest, summary="Timestamps of every frame")
def get_manifest(video_id: int, db: Session = Depends(get_db)) -> FrameManifest:
    video, rows = frame_service.get_manifest(db, video_id)
    return FrameManifest(video_id=video.id, frame_count=len(rows), time_base=video.time_base,
                         pts=[pts for pts, _ in rows], timestamps=[seconds for _, seconds in rows])


@router.get("/{frame_index}", response_model=FrameOut, summary="Metadata of one frame")
def get_frame(video_id: int, frame_index: int, db: Session = Depends(get_db)) -> FrameOut:
    return FrameOut.model_validate(frame_service.get_frame(db, video_id, frame_index))


@router.get("/{frame_index}/image", summary="The JPEG of one frame",
            response_class=FileResponse,
            responses={200: {"content": {"image/jpeg": {}},
                             "description": "JPEG bytes. Identity is repeated in the "
                                            "X-Frame-Index / X-Frame-Pts / X-Frame-Checksum headers."}})
def get_frame_image(video_id: int, frame_index: int, db: Session = Depends(get_db)) -> FileResponse:
    frame = frame_service.get_frame(db, video_id, frame_index)
    return FileResponse(
        frame_service.get_frame_image_path(frame), media_type="image/jpeg",
        headers={
            "X-Frame-Index": str(frame.frame_index),
            "X-Frame-Pts": str(frame.pts),
            "X-Frame-Timestamp": repr(frame.timestamp_seconds),
            "X-Frame-Checksum": frame.checksum,
            "Cache-Control": NO_HTTP_CACHE,
        })
