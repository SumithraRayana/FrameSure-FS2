"""Response models for videos and frames."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class VideoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_filename: str
    mime_type: str
    file_size: int
    kind: str
    duration: float | None
    nominal_fps: str | None
    average_fps: float | None
    time_base: str | None
    frame_rate_mode: str | None
    min_frame_gap_ms: float | None
    max_frame_gap_ms: float | None
    width: int | None
    height: int | None
    # The assignment says POST /videos "returns its ID and frame count".
    frame_count: int = Field(validation_alias="total_frames")
    processing_status: str
    error_message: str | None
    created_at: datetime


class VideoListItem(VideoOut):
    box_count: int = 0


class FrameOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    video_id: int
    frame_index: int
    pts: int
    timestamp_seconds: float
    width: int
    height: int
    checksum: str


class FrameManifest(BaseModel):
    """Compact timeline for the player: timestamps[i] belongs to frame i."""
    video_id: int
    frame_count: int
    time_base: str | None
    pts: list[int]
    timestamps: list[float]
