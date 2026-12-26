"""Request and response models for bounding boxes.

All coordinates are IMAGE PIXELS of the extracted frame: (x, y) is the
top-left corner, width/height extend right and down. Same as COCO `bbox`.
"""
from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

LABEL_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9 _\-]{0,49}$"
MIN_BOX_SIZE_PX = 1.0

Label = Field(min_length=1, max_length=50, pattern=LABEL_PATTERN,
              description="Category name, e.g. 'boat'. Created automatically if new.")


class BoxCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    frame_index: int = Field(ge=0, validation_alias=AliasChoices("frame_index", "frame"),
                             description="Zero-based frame the reviewer was looking at.")
    label: str = Label
    x: float = Field(ge=0, allow_inf_nan=False)
    y: float = Field(ge=0, allow_inf_nan=False)
    width: float = Field(ge=MIN_BOX_SIZE_PX, allow_inf_nan=False)
    height: float = Field(ge=MIN_BOX_SIZE_PX, allow_inf_nan=False)
    expected_frame_checksum: str | None = Field(
        default=None, min_length=64, max_length=64,
        description="SHA-256 of the frame image the client displayed (X-Frame-Checksum header). "
                    "If given and it does not match the stored frame, the save is rejected.")


class BoxUpdate(BaseModel):
    """PATCH body. `id` says which box; every other field is optional."""
    model_config = ConfigDict(extra="forbid")

    id: int
    label: str | None = Field(default=None, min_length=1, max_length=50, pattern=LABEL_PATTERN)
    x: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    y: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    width: float | None = Field(default=None, ge=MIN_BOX_SIZE_PX, allow_inf_nan=False)
    height: float | None = Field(default=None, ge=MIN_BOX_SIZE_PX, allow_inf_nan=False)
    version: int | None = Field(
        default=None,
        description="Version the client last saw. If given and stale, the server answers 409.")


class BoxDeleteBody(BaseModel):
    id: int


class BoxOut(BaseModel):
    id: int
    video_id: int
    frame_index: int
    label: str
    category_id: int
    x: float
    y: float
    width: float
    height: float
    version: int
    # Exact identity of the frame this box is attached to.
    frame_pts: int
    frame_timestamp_seconds: float
    frame_checksum: str
    created_at: datetime
    updated_at: datetime


class FrameBoxCount(BaseModel):
    frame_index: int
    count: int


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class CategoryCreate(BaseModel):
    name: str = Label
