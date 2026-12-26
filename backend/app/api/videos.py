"""Video endpoints: upload, list, read, delete, download original."""
from fastapi import APIRouter, Depends, File, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ValidationError
from app.schemas.video import VideoListItem, VideoOut
from app.services import storage, video_service

router = APIRouter(prefix="/videos", tags=["videos"])


@router.post("", response_model=VideoOut, status_code=201,
             summary="Upload a clip; returns its id and frame count")
def upload_video(file: UploadFile = File(..., description="The video file (multipart field `file`)"),
                 db: Session = Depends(get_db)) -> VideoOut:
    """Stores the clip, decodes every frame and answers when the clip is ready.

    Processing is synchronous on purpose: the response already contains the
    final `frame_count`, and a clip under a minute takes a few seconds.
    """
    if not file.filename:
        raise ValidationError("The upload has no file name.")
    mime_type = file.content_type or "application/octet-stream"
    temp_path = video_service.save_upload_to_temp(file.file, file.filename, mime_type)
    video = video_service.ingest_video(db, temp_path, original_filename=file.filename,
                                       mime_type=mime_type, kind="upload")
    return VideoOut.model_validate(video)


@router.get("", response_model=list[VideoListItem], summary="List all videos")
def list_videos(db: Session = Depends(get_db)) -> list[VideoListItem]:
    items = []
    for video, box_count in video_service.list_videos(db):
        item = VideoListItem.model_validate(video)
        item.box_count = box_count
        items.append(item)
    return items


@router.get("/{video_id}", response_model=VideoOut, summary="One video's metadata")
def get_video(video_id: int, db: Session = Depends(get_db)) -> VideoOut:
    return VideoOut.model_validate(video_service.get_video(db, video_id))


@router.delete("/{video_id}", status_code=204, summary="Delete a video, its frames and its boxes")
def delete_video(video_id: int, db: Session = Depends(get_db)) -> Response:
    video_service.delete_video(db, video_id)
    return Response(status_code=204)


@router.get("/{video_id}/file", summary="The original uploaded file (used by the Seek Lab)")
def download_original(video_id: int, db: Session = Depends(get_db)) -> FileResponse:
    video = video_service.get_video(db, video_id)
    path = storage.resolve_inside_data_dir(video.storage_path or "")
    return FileResponse(path, media_type=video.mime_type if video.mime_type.startswith("video/")
                        else "video/mp4")
