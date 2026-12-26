"""`videos` and `frames` tables.

A Video owns many Frames. Each Frame row is one decoded picture of the video:
its position (frame_index), its real presentation timestamp (pts) and the
JPEG file that was extracted for it.
"""
from datetime import datetime

from sqlalchemy import (BigInteger, CheckConstraint, DateTime, Float, ForeignKey, Integer,
                        String, Text, UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Video(Base):
    __tablename__ = "videos"
    __table_args__ = (
        CheckConstraint("processing_status IN ('processing','ready','failed')",
                        name="ck_videos_status"),
        CheckConstraint("kind IN ('upload','test_cfr','test_vfr','demo')", name="ck_videos_kind"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    original_filename: Mapped[str] = mapped_column(String(255))   # what the user called it (display only)
    filename: Mapped[str | None] = mapped_column(String(64))      # safe name we chose on disk
    storage_path: Mapped[str | None] = mapped_column(String(255)) # relative to DATA_DIR
    mime_type: Mapped[str] = mapped_column(String(100))
    file_size: Mapped[int] = mapped_column(BigInteger)
    kind: Mapped[str] = mapped_column(String(16), default="upload")

    duration: Mapped[float | None] = mapped_column(Float)         # seconds
    nominal_fps: Mapped[str | None] = mapped_column(String(32))   # ffprobe r_frame_rate, e.g. "30000/1001"
    average_fps: Mapped[float | None] = mapped_column(Float)
    time_base: Mapped[str | None] = mapped_column(String(32))     # e.g. "1/90000": seconds per pts tick
    frame_rate_mode: Mapped[str | None] = mapped_column(String(8))  # "cfr" or "vfr", measured from pts gaps
    min_frame_gap_ms: Mapped[float | None] = mapped_column(Float)
    max_frame_gap_ms: Mapped[float | None] = mapped_column(Float)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    total_frames: Mapped[int] = mapped_column(Integer, default=0)

    processing_status: Mapped[str] = mapped_column(String(16), default="processing")
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    frames: Mapped[list["Frame"]] = relationship(
        back_populates="video", cascade="all, delete-orphan", passive_deletes=True,
        order_by="Frame.frame_index")


class Frame(Base):
    __tablename__ = "frames"
    __table_args__ = (
        # One row per (video, position). Annotations point at this pair.
        UniqueConstraint("video_id", "frame_index", name="uq_frames_video_frame"),
        CheckConstraint("frame_index >= 0", name="ck_frames_index_nonnegative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    video_id: Mapped[int] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"))
    frame_index: Mapped[int] = mapped_column(Integer)             # zero-based, presentation order
    pts: Mapped[int] = mapped_column(BigInteger)                  # timestamp in time_base ticks
    timestamp_seconds: Mapped[float] = mapped_column(Float)       # pts * time_base
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    frame_path: Mapped[str] = mapped_column(String(255))          # relative to DATA_DIR
    checksum: Mapped[str] = mapped_column(String(64))             # SHA-256 of the JPEG bytes

    video: Mapped[Video] = relationship(back_populates="frames")
